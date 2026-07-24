"""Truy vấn /inpatients — danh sách lượt điều trị từ silver luồng ingest.

Mỗi dòng = 1 lượt điều trị (`fact_dieu_tri`) kèm tên BN, khoa, ngày nhập viện,
ALOS (số ngày nằm tới lúc ra viện hoặc tới hiện tại), trạng thái điều trị và cờ
nguy kịch. Chỉ lấy đúng các trường phục vụ bảng — không dựng NEWS2/ICD/pathway
(HIS không chấm những thứ đó, xem lịch sử feature).
"""

from ...common.repository import BaseNoiTruRepository


class InpatientsRepository(BaseNoiTruRepository):
    def inpatients_silver(self) -> list[dict]:
        """Danh sách BN nội trú. Nguy kịch lên đầu, rồi mới nhập viện gần nhất.

        ALOS = số ngày từ nhập viện tới `time_ra_vien` (đã ra viện) hoặc tới BÂY
        GIỜ (đang nằm) — đúng `DATE_DIFF('day', ...)`. `time_nhap_vien_dt` trả dạng
        ISO-8601 để FE format ngày. LEFT JOIN + coalesce để một dim khuyết không
        làm rơi dòng.
        """
        return self._q(
            f"SELECT dt.ma_benh_nhan                       AS ma_benh_nhan, "
            f"       coalesce(bn.ten_benh_nhan, dt.ma_benh_nhan) AS ten_benh_nhan, "
            f"       coalesce(pb.ten_phong_ban, '—')       AS ten_phong_ban, "
            f"       to_iso8601(dt.time_nhap_vien_dt)      AS time_nhap_vien_dt, "
            f"       CAST(date_diff('day', dt.time_nhap_vien_dt, "
            f"            coalesce(dt.time_ra_vien, current_timestamp)) AS integer) AS alos, "
            f"       coalesce(tt.ten_trang_thai_dt, '—')   AS ten_trang_thai_dt, "
            f"       coalesce(dt.is_nguy_kich, false)      AS is_nguy_kich "
            f"FROM {self.silver.table('fact_dieu_tri')} dt "
            f"LEFT JOIN {self.silver.table('dim_benh_nhan')} bn ON bn.ma_benh_nhan = dt.ma_benh_nhan "
            f"LEFT JOIN {self.silver.table('dim_phong_ban')} pb ON pb.ma_phong_ban = dt.ma_phong_ban "
            f"LEFT JOIN {self.silver.table('dim_trang_thai_dt')} tt ON tt.trang_thai_dt_id = dt.trang_thai "
            f"ORDER BY dt.is_nguy_kich DESC, dt.time_nhap_vien_dt DESC", [])
