"""Truy vấn /radiology/kpi-daily — chuỗi ngày của mart CĐHA, để FE vẽ biểu đồ."""

from ...common.repository import BaseClsRepository


class RadiologyKpiDailyRepository(BaseClsRepository):
    def daily(self, limit: int) -> list[dict]:
        return self._daily(
            "mart_radiology_kpi", "date_key, so_ca_cdha, phut_tra_kq_tb", limit)
