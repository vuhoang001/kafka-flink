"""Truy vấn /visits — danh sách lượt khám, PHÂN TRANG DƯỚI SQL.

Phân trang bằng OFFSET/LIMIT + một câu COUNT riêng, KHÔNG kéo trọn về rồi cắt ở
Python như /bor-by-department: `fact_kham_chua_benh` là bảng lớn nhất của luồng
ingest và còn lớn thêm mỗi nhịp simulator. Đây cũng là cách
`m01/features/patients_in_exam` làm.

Mọi giá trị người dùng gửi vào đều đã qua `gold.safe_str` / `gold.safe_date` ở
service, hoặc được ép `int()` tại chỗ — không nối chuỗi thô vào SQL.

BỐN DIM ĐỀU LEFT JOIN, không INNER: một lượt có `trang_thai_xn_id` mà dim chưa
khai vẫn phải nằm trong danh sách và vẫn phải được đếm vào tổng. INNER JOIN sẽ
lặng lẽ bỏ nó, và tổng trong drawer hụt so với tile KPI mà không ai hiểu vì sao.
"""

from ...common.repository import BaseExecutiveRepository

# Cách sắp xếp cho phép → biểu thức ORDER BY. Khoá là tên FE gửi lên; giá trị là
# SQL, nên KHÔNG BAO GIỜ lấy trực tiếp input người dùng làm ORDER BY.
SORTS = {
    "moi_nhat": "f.time_dang_ky_kham DESC",
    "cu_nhat": "f.time_dang_ky_kham ASC",
    # Chờ lâu nhất lên đầu — câu hỏi điều hành hay gặp nhất khi mở drawer này.
    "cho_lau": "cho_phut DESC NULLS LAST",
    "ten": "ten_benh_nhan ASC",
}


class VisitsRepository(BaseExecutiveRepository):
    def visits(self, offset: int, limit: int, sort: str, ngay: str | None,
               q: str | None, trang_thai_kham: int | None, trang_thai_xn: int | None,
               khoa: str | None, cap_cuu: bool | None,
               thanh_toan: int | None) -> tuple[list[dict], int]:
        src = self.silver
        moc = f"DATE '{ngay}'" if ngay else "current_date"

        conds = [f"{self._ngay('f.time_dang_ky_kham')} = {moc}"]
        if q:
            conds.append(f"(lower(coalesce(bn.ten_benh_nhan, '')) LIKE lower('%{q}%') "
                         f"OR lower(f.benh_nhan_ma) LIKE lower('%{q}%'))")
        if trang_thai_kham is not None:
            conds.append(f"f.trang_thai_kham_id = {int(trang_thai_kham)}")
        if trang_thai_xn is not None:
            conds.append(f"f.trang_thai_xn_id = {int(trang_thai_xn)}")
        if thanh_toan is not None:
            conds.append(f"f.ma_tt_thanh_toan = {int(thanh_toan)}")
        if khoa:
            # Khớp ĐÚNG tên khoa: người gọi duy nhất là dropdown "Khoa" của FE, nó
            # luôn gửi tên đầy đủ lấy từ chính `dim_phong_ban`. Khớp một phần chỉ
            # tạo bẫy "Nội tổng hợp" kéo theo "Nội tổng hợp 2" (xem m02/inpatients).
            conds.append(f"lower(coalesce(pb.ten_phong_ban, '')) = lower('{khoa}')")
        if cap_cuu is not None:
            conds.append(f"coalesce(f.is_ca_cap_cuu, false) = {str(cap_cuu).lower()}")
        where = "WHERE " + " AND ".join(conds)

        frm = (
            f"FROM {src.table('fact_kham_chua_benh')} f "
            f"LEFT JOIN {src.table('dim_benh_nhan')} bn ON bn.ma_benh_nhan = f.benh_nhan_ma "
            f"LEFT JOIN {src.table('dim_phong_ban')} pb ON pb.ma_phong_ban = f.ma_phong_ban "
            f"LEFT JOIN {src.table('dim_trang_thai_kham')} tk "
            f"       ON tk.trang_thai_kham_id = f.trang_thai_kham_id "
            f"LEFT JOIN {src.table('dim_trang_thai_xn')} tx "
            f"       ON tx.trang_thai_xn_id = f.trang_thai_xn_id "
            f"LEFT JOIN {src.table('dim_tt_thanh_toan')} tt "
            f"       ON tt.ma_tt_thanh_toan = f.ma_tt_thanh_toan ")

        rows = self._q(f"SELECT count(*) AS total {frm}{where}", None)
        total = int(rows[0]["total"]) if rows and rows[0]["total"] else 0
        if not total:
            return [], 0

        # `cho_phut`: lượt chưa vào khám thì chờ tới BÂY GIỜ, không phải NULL —
        # người đang đợi 90 phút là thông tin quan trọng nhất của bảng này.
        cho_phut = (f"date_diff('minute', {src.ts('f.time_dang_ky_kham')}, "
                    f"coalesce({src.ts('f.time_bat_dau_kham')}, current_timestamp))")

        items = self._q(
            f"SELECT f.so_kham_benh_id, "
            f"       f.benh_nhan_ma AS ma_benh_nhan, "
            f"       coalesce(bn.ten_benh_nhan, f.benh_nhan_ma) AS ten_benh_nhan, "
            f"       coalesce(pb.ten_phong_ban, '—') AS ten_phong_ban, "
            f"       f.ma_nhan_vien, "
            f"       coalesce(tk.trang_thai_kham_desc, '—') AS trang_thai_kham, "
            f"       coalesce(tx.trang_thai_xn_desc, '—') AS trang_thai_xn, "
            f"       coalesce(tt.ma_thanh_toan_decs, '—') AS trang_thai_thanh_toan, "
            f"       to_iso8601({src.ts('f.time_dang_ky_kham')}) AS time_dang_ky_kham, "
            f"       to_iso8601({src.ts('f.time_bat_dau_kham')}) AS time_bat_dau_kham, "
            f"       CAST({cho_phut} AS integer) AS cho_phut, "
            f"       coalesce(f.is_ca_cap_cuu, false) AS is_ca_cap_cuu "
            f"{frm}{where} "
            f"ORDER BY {SORTS.get(sort, SORTS['moi_nhat'])} "
            f"OFFSET {int(offset)} LIMIT {int(limit)}", [])
        return items, total
