"""Truy vấn cho /kpis — 4 KPI hôm nay, mỗi card một câu, đọc từ SILVER (iceberg)."""

from ...common.repository import BaseKcbRepository


class KpisRepository(BaseKcbRepository):
    def _fact(self) -> str:
        return self.silver.table("fact_kham_chua_benh")

    def count_visits_today(self):
        return self._q(
            f"SELECT count(*) AS tong_luot_kham "
            f"FROM {self._fact()} WHERE date(time_dang_ky_kham) = current_date", None)

    def wait_avg_today(self):
        return self._q(
            f"SELECT sum(date_diff('minute', time_dang_ky_kham, time_bat_dau_kham)) AS tong_cho, "
            f"       count(*) AS tong_luot "
            f"FROM {self._fact()} WHERE date(time_dang_ky_kham) = current_date and trang_thai_kham_id = 1", None)

    def count_emergency_today(self):
        return self._q(
            f"SELECT count(*) AS tong_luot_kham "
            f"FROM {self._fact()} "
            f"WHERE date(time_dang_ky_kham) = current_date and is_ca_cap_cuu = true", None)

    def max_wait_today(self):
        return self._q(
            f"SELECT max(date_diff('minute', time_dang_ky_kham, "
            f"           COALESCE(time_bat_dau_kham, current_timestamp))) AS cho_max "
            f"FROM {self._fact()} "
            f"WHERE trang_thai_kham_id = 1 AND date(time_dang_ky_kham) = current_date", None)
