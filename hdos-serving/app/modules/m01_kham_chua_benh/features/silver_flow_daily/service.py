"""Business logic /silver/flow-daily."""

from app.shared import gold

from .repository import SilverFlowDailyRepository


class SilverFlowDailyService:
    def __init__(self, repo: SilverFlowDailyRepository):
        self.repo = repo

    def silver_flow_daily(self, limit, order) -> list[dict]:
        return self.repo.silver_flow_daily(gold.safe_limit(limit), order)
