"""Business logic /status-breakdown."""

from app.shared import gold

from .repository import StatusBreakdownRepository


class StatusBreakdownService:
    def __init__(self, repo: StatusBreakdownRepository):
        self.repo = repo

    def status_breakdown(self, ngay) -> list[dict]:
        return self.repo.status_breakdown(gold.safe_date(ngay, "ngay"))
