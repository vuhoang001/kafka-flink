"""Business logic /max-waiting-by-day — mặc định 7 ngày gần nhất; envelope kèm from/to."""

from datetime import date, timedelta

from app.shared import gold

from ...common.pagination import envelope
from .repository import MaxWaitingByDayRepository


class MaxWaitingByDayService:
    def __init__(self, repo: MaxWaitingByDayRepository):
        self.repo = repo

    def _default_last_n_days(self, days: int = 7):
        d = self.repo.latest_registration_date()
        if not d:
            return None, None
        latest = date.fromisoformat(d)
        return str(latest - timedelta(days=days - 1)), str(latest)

    def max_waiting_by_day(self, page, page_size, from_date, to_date) -> dict:
        from_r = gold.safe_date(from_date, "from") if from_date else None
        to_r = gold.safe_date(to_date, "to") if to_date else None
        if not from_r and not to_r:
            from_r, to_r = self._default_last_n_days(7)
        items, total = self.repo.max_waiting_by_day(page_size, (page - 1) * page_size, from_r, to_r)
        return envelope(items, total, page, page_size, **{"from": from_r, "to": to_r})
