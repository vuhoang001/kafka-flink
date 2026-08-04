"""Truy vấn /inpatients — bệnh nhân ĐANG nội trú, phân trang dưới SQL.

CHỈ LẤY ĐỢT ĐANG MỞ (`time_ra_vien IS NULL`) — khác `/api/v1/m02/inpatients`, vốn
trả TOÀN BỘ lịch sử `fact_dieu_tri` (phần lớn đã ra viện) rồi để FE lọc mặc định
"Đang điều trị". Ở đây phải chặn ngay trong SQL vì drawer này mở ra từ tile "BN nội
trú: 39", và con số đó chỉ đếm đợt đang mở; trả cả lịch sử thì bảng có hàng trăm
dòng người đã về từ lâu trong khi dải tổng hợp nói 39.

`co_giuong` — có sự kiện giường ĐANG MỞ hay không. Đây là chỗ giải thích phần chênh
giữa tile "BN nội trú" (đếm bệnh nhân) và biểu đồ "Công suất giường" (đếm giường):
bệnh nhân đã nhập viện mà chưa được gán giường thì `co_giuong = false`. Trước 30/07/2026
phần chênh này lên tới 15 người vì simulator gán trùng giường (xem
`tools/simulator.py: _nap_trang_thai_dang_mo`); nay thường là 0–2 người đang chuyển giường.

`so_ngay_dt` tính lại bằng `date_diff` tới BÂY GIỜ chứ không đọc cột `so_ngay_dt`
của fact: cột đó là ảnh chụp lúc ghi, đợt nằm 5 ngày mà ghi từ hôm đầu thì vẫn ghi 0.

BÁC SĨ ĐIỀU TRỊ — TÊN, không phải mã (03/08/2026). `fact_dieu_tri` chỉ giữ
`ma_bac_si_dt`, nên phải LEFT JOIN `dim_nhan_vien` mới ra tên. Đây KHÔNG phá luật
"dashboard đừng thêm bảng mới cho nó" ghi ở `core/sources.py: ExecutiveSources`:
`dim_nhan_vien` đã nằm sẵn trong cùng schema silver và đã có ba module nghiệp vụ
đọc (m03 lab_critical_values, m04 ê-kíp mổ, m09 nhân sự) — ở đây chỉ đọc lại.

LEFT chứ không INNER: mã bác sĩ trong fact có thể trống hoặc không khớp dim, INNER
sẽ ÂM THẦM NUỐT MẤT những đợt điều trị đó khỏi cả bảng lẫn `count(*)`, làm tổng
lệch tile. Dim khoá theo `ma_nhan_vien` (1 dòng/người) nên join không nhân dòng —
cùng lập luận với hai LEFT JOIN dim đã có sẵn ở đây.
"""

from ...common.repository import BaseExecutiveRepository

SORTS = {
    # Nguy kịch lên đầu rồi mới nhập viện gần nhất — mặc định của m02/inpatients.
    "nguy_kich": "is_nguy_kich DESC, dt.time_nhap_vien_dt DESC",
    "moi_nhat": "dt.time_nhap_vien_dt DESC",
    "lau_nhat": "dt.time_nhap_vien_dt ASC",
    "nam_lau": "so_ngay_dt DESC",
    "ten": "ten_benh_nhan ASC",
    "khoa": "ten_phong_ban ASC, dt.time_nhap_vien_dt DESC",
}


class InpatientsRepository(BaseExecutiveRepository):
    def inpatients(self, offset: int, limit: int, sort: str, q: str | None,
                   khoa: str | None, nguy_kich: bool | None,
                   nhap_hom_nay: bool | None, tu_ngay: str | None,
                   den_ngay: str | None, co_giuong: bool | None,
                   bac_si: str | None = None) -> tuple[list[dict], int]:
        src = self.silver
        ts_nhap = src.ts("dt.time_nhap_vien_dt")

        # Sự kiện giường đang mở của đợt — EXISTS chứ không JOIN: một đợt có thể có
        # nhiều sự kiện và JOIN sẽ nhân dòng, làm tổng đếm sai.
        co_gi_sql = (
            f"EXISTS (SELECT 1 FROM {src.table('fact_giuong_thay_doi')} g "
            f"        WHERE g.luot_dieu_tri_id = dt.luot_dieu_tri_id "
            f"          AND g.time_ket_thuc_nam IS NULL)")

        conds = ["dt.time_ra_vien IS NULL"]
        if q:
            conds.append(f"(lower(coalesce(bn.ten_benh_nhan, '')) LIKE lower('%{q}%') "
                         f"OR lower(dt.ma_benh_nhan) LIKE lower('%{q}%'))")
        if khoa:
            conds.append(f"lower(coalesce(pb.ten_phong_ban, '')) = lower('{khoa}')")
        if nguy_kich is not None:
            conds.append(f"coalesce(dt.is_nguy_kich, false) = {str(nguy_kich).lower()}")
        if nhap_hom_nay:
            conds.append(f"date({ts_nhap}) = current_date")
        if tu_ngay:
            conds.append(f"date({ts_nhap}) >= DATE '{tu_ngay}'")
        if den_ngay:
            conds.append(f"date({ts_nhap}) <= DATE '{den_ngay}'")
        if co_giuong is not None:
            conds.append(co_gi_sql if co_giuong else f"NOT {co_gi_sql}")
        # Khớp cả TÊN lẫn MÃ bác sĩ: người dùng gõ "Hùng" hay "BS007" đều ra. Cùng
        # kiểu khớp một phần, không phân biệt hoa thường như bộ lọc bệnh nhân.
        if bac_si:
            conds.append(f"(lower(coalesce(nv.ten_nhan_vien, '')) LIKE lower('%{bac_si}%') "
                         f"OR lower(coalesce(dt.ma_bac_si_dt, '')) LIKE lower('%{bac_si}%'))")
        where = "WHERE " + " AND ".join(conds)

        frm = (
            f"FROM {src.table('fact_dieu_tri')} dt "
            f"LEFT JOIN {src.table('dim_benh_nhan')} bn ON bn.ma_benh_nhan = dt.ma_benh_nhan "
            f"LEFT JOIN {src.table('dim_phong_ban')} pb ON pb.ma_phong_ban = dt.ma_phong_ban "
            f"LEFT JOIN {src.table('dim_nhan_vien')} nv ON nv.ma_nhan_vien = dt.ma_bac_si_dt ")

        rows = self._q(f"SELECT count(*) AS total {frm}{where}", None)
        total = int(rows[0]["total"]) if rows and rows[0]["total"] else 0
        if not total:
            return [], 0

        items = self._q(
            f"SELECT CAST(dt.luot_dieu_tri_id AS varchar) AS luot_dieu_tri_id, "
            f"       dt.ma_benh_nhan, "
            f"       coalesce(bn.ten_benh_nhan, dt.ma_benh_nhan) AS ten_benh_nhan, "
            f"       coalesce(pb.ten_phong_ban, '—') AS ten_phong_ban, "
            f"       dt.ma_bac_si_dt, nv.ten_nhan_vien AS ten_bac_si_dt, "
            f"       dt.ma_giuong_benh, "
            f"       to_iso8601({ts_nhap}) AS time_nhap_vien_dt, "
            f"       CAST(date_diff('day', {ts_nhap}, current_timestamp) AS integer) AS so_ngay_dt, "
            f"       coalesce(dt.is_nguy_kich, false) AS is_nguy_kich, "
            f"       {co_gi_sql} AS co_giuong "
            f"{frm}{where} "
            f"ORDER BY {SORTS.get(sort, SORTS['nguy_kich'])} "
            f"OFFSET {int(offset)} LIMIT {int(limit)}", [])
        return items, total
