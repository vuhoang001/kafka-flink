"""Business logic /lab/kpi-daily — không có mock, chưa đọc được thì trả []."""

from .repository import LabKpiDailyRepository


class LabKpiDailyService:
    def __init__(self, repo: LabKpiDailyRepository):
        self.repo = repo

    def daily(self, limit: int) -> list[dict]:
        return self.repo.daily(limit)
