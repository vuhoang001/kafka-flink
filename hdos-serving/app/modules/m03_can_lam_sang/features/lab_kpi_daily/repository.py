"""Truy vấn /lab/kpi-daily — chuỗi ngày của mart XN, để FE vẽ biểu đồ."""

from ...common.repository import BaseClsRepository


class LabKpiDailyRepository(BaseClsRepository):
    def daily(self, limit: int) -> list[dict]:
        return self._daily(
            "mart_lab_kpi", "date_key, so_xet_nghiem, tat_phut_tb", limit)
