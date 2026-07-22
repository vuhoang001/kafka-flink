"""Business logic /flow-daily — làm sạch input rồi gọi repo."""

from app.shared import gold

from .repository import FlowDailyRepository


class FlowDailyService:
    def __init__(self, repo: FlowDailyRepository):
        self.repo = repo

    def flow_daily(self, from_date, to_date, limit, order) -> list[dict]:
        return self.repo.flow_daily(
            gold.safe_date(from_date, "from"),
            gold.safe_date(to_date, "to"),
            gold.safe_limit(limit), order)
