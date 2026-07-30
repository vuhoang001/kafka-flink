"""Truy vấn /silver/visits-by-department — join fact silver × dim_phong_ban silver.

Thời gian chờ = từ lúc đăng ký tới lúc ĐƯỢC GỌI VÀO khám; lượt chưa được gọi
(`time_bat_dau_kham` null) thì tính tới BÂY GIỜ qua COALESCE(..., current_timestamp).
Bỏ COALESCE thì avg lặng lẽ bỏ qua đúng nhóm đang chờ lâu nhất — càng tắc số càng
đẹp. `dang_cho`/`cho_max_phut` cấp dữ liệu cho card "Tải theo phòng khám".

Không truyền `ngay` ⇒ lọc theo `current_date`, tức NGÀY HIỆN TẠI thật, đúng như
tiêu đề card "(Ngày hôm nay)". Trước đây mặc định là `max(date(time_dang_ky_kham))`
— ngày mới nhất CÓ dữ liệu — nên hôm nào chưa ingest thì card vẫn hiện số của ngày
cũ như thể là hôm nay. Nay hôm nào chưa có lượt khám thì bảng rỗng, đó là đúng.

⚠️ time_dang_ky_kham là giờ VN không kèm offset: session Trino phải là
Asia/Ho_Chi_Minh (trino_client đã set), chạy ở UTC thì khoa nào còn người chờ sẽ
ra số ÂM — và `current_date` cũng lệch ngày quanh nửa đêm.
"""

from ...common.repository import BaseKcbRepository


class SilverVisitsByDepartmentRepository(BaseKcbRepository):
    def silver_visits_by_department(self, ngay: str | None, limit: int):
        ngay_sql = f"DATE '{ngay}'" if ngay else self._ngay_bao_cao_silver
        cho = ("date_diff('minute', f.time_dang_ky_kham, "
               "COALESCE(f.time_bat_dau_kham, current_timestamp))")
        return self._q(
            f"SELECT f.ma_phong_ban, "
            f"       p.ten_phong_ban, "
            f"       count(*)                              AS so_luot, "
            f"       count_if(f.time_bat_dau_kham IS NULL) AS dang_cho, "
            f"       CAST(round(avg({cho})) AS integer)    AS cho_tb_phut, "
            f"       CAST(max({cho}) AS integer)           AS cho_max_phut "
            f"FROM {self.silver.table('fact_kham_chua_benh')} f "
            f"LEFT JOIN {self.silver.table('dim_phong_ban')} p "
            f"       ON p.ma_phong_ban = f.ma_phong_ban "
            f"WHERE date(f.time_dang_ky_kham) = {ngay_sql} "
            f"GROUP BY f.ma_phong_ban, p.ten_phong_ban "
            f"ORDER BY cho_tb_phut DESC LIMIT {limit}", [])
