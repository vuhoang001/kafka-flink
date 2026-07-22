"""Truy vấn /silver/kpis — tính thẳng từ iceberg.hdos_silver.fact_kham_chua_benh."""

from ...common.repository import BaseKcbRepository


class SilverKpisRepository(BaseKcbRepository):
    def silver_kpis(self, ngay: str | None):
        where = (f"WHERE date(time_dang_ky_kham) = DATE '{ngay}'"
                 if ngay else f"WHERE date(time_dang_ky_kham) = {self._ngay_moi_silver}")
        cp = self._cho_phut_silver
        return self._q(
            f"SELECT max(date(time_dang_ky_kham))      AS ngay, "
            f"       count(*)                          AS tong_luot_kham, "
            f"       round(avg({cp}))                  AS cho_kham_tb, "
            f"       max({cp})                         AS cho_max, "
            f"       count_if(is_ca_cap_cuu)           AS cap_cuu "
            f"FROM {self.silver.table('fact_kham_chua_benh')} {where}", None)
