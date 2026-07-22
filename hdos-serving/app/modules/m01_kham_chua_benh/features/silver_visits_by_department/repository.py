"""Truy vấn /silver/visits-by-department — join fact silver × dim_phong_ban silver."""

from ...common.repository import BaseKcbRepository


class SilverVisitsByDepartmentRepository(BaseKcbRepository):
    def silver_visits_by_department(self, ngay: str | None, limit: int):
        ngay_sql = f"DATE '{ngay}'" if ngay else self._ngay_moi_silver
        cp = self._cho_phut_silver
        return self._q(
            f"SELECT p.ten_phong_ban              AS departmentname, "
            f"       count(*)                     AS so_chi_dinh, "
            f"       p.ma_phong_ban, "
            f"       CAST(round(avg({cp})) AS integer) AS cho_tb_phut, "
            f"       count_if(f.is_ca_cap_cuu)    AS cap_cuu, "
            f"       date(f.time_dang_ky_kham)    AS ngay "
            f"FROM {self.silver.table('fact_kham_chua_benh')} f "
            f"JOIN {self.silver.table('dim_phong_ban')} p ON p.ma_phong_ban = f.ma_phong_ban "
            f"WHERE date(f.time_dang_ky_kham) = {ngay_sql} "
            f"GROUP BY p.ten_phong_ban, p.ma_phong_ban, date(f.time_dang_ky_kham) "
            f"ORDER BY count(*) DESC LIMIT {limit}", [])
