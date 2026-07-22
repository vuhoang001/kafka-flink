"""Business logic /emergency-visits."""

from app.shared import gold

from ...common.pagination import envelope
from .repository import EmergencyVisitsRepository


class EmergencyVisitsService:
    def __init__(self, repo: EmergencyVisitsRepository):
        self.repo = repo

    def emergency_visits(self, page, page_size, trang_thai, ngay) -> dict:
        ngay_resolved = gold.safe_date(ngay, "ngay") if ngay else None
        items, total = self.repo.emergency_visits(
            page_size, (page - 1) * page_size, trang_thai, ngay_resolved)
        return envelope(items, total, page, page_size, ngay=ngay_resolved)
