"""Truy vấn /visits-by-department — mart đã tổng hợp (DM)."""

from ...common.repository import BaseKcbRepository


class VisitsByDepartmentRepository(BaseKcbRepository):
    def visits_by_department(self, dept_esc: str | None, ngay: str | None, limit: int):
        where = self._ngay_filter_dm("visits_by_department", ngay)
        if dept_esc:
            where += f" AND lower(ten_phong_ban) LIKE lower('%{dept_esc}%')"
        return self._q(
            f"SELECT ten_phong_ban        AS departmentname, "
            f"       luot_kham            AS so_chi_dinh, "
            f"       CAST(NULL AS double) AS doanh_thu, "
            f"       CAST(NULL AS double) AS phan_bhyt, "
            f"       ngay, ma_phong_ban, "
            f"       CAST(cho_tb_phut AS integer) AS cho_tb_phut, cap_cuu "
            f"FROM {self.dm.table('visits_by_department')} {where} "
            f"ORDER BY luot_kham DESC LIMIT {limit}", [])

#  SELECT
#  kham_chua_benh.ma_phong_ban,
#       phong_ban.ten_phong_ban,
#       count(*)                                            AS so_luot,
#       count_if(kham_chua_benh.time_bat_dau_kham IS NULL)  AS dang_cho,
#       CAST(round(avg(date_diff('minute',
#           kham_chua_benh.time_dang_ky_kham,
#           COALESCE(kham_chua_benh.time_bat_dau_kham, current_timestamp)))) AS integer) AS cho_tb_phut,
#       max(date_diff('minute',
#           kham_chua_benh.time_dang_ky_kham,
#           COALESCE(kham_chua_benh.time_bat_dau_kham, current_timestamp)))  AS cho_max_phut
# (catalog `iceberg` đã gỡ — thay bằng HDOS_SILVER_SCHEMA, mặc định hdos_silver.hdos_silver)
#   FROM hdos_silver.hdos_silver.fact_kham_chua_benh kham_chua_benh
#   LEFT JOIN hdos_silver.hdos_silver.dim_phong_ban phong_ban
#          ON phong_ban.ma_phong_ban = kham_chua_benh.ma_phong_ban
#   WHERE date(kham_chua_benh.time_dang_ky_kham) = current_date
#   GROUP BY kham_chua_benh.ma_phong_ban, phong_ban.ten_phong_ban
#   ORDER BY cho_tb_phut DESC
