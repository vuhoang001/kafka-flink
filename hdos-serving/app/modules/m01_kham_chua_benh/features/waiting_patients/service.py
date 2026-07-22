"""Business logic /waiting-patients."""

from app.shared import gold

from ...common.pagination import envelope
from .repository import WaitingPatientsRepository


class WaitingPatientsService:
    def __init__(self, repo: WaitingPatientsRepository):
        self.repo = repo

    def waiting_patients(self, page, page_size, trang_thai, q, ngay) -> dict:
        ngay_resolved = gold.safe_date(ngay, "ngay") if ngay else None
        items, total = self.repo.waiting_patients(
            page_size, (page - 1) * page_size, trang_thai,
            gold.safe_str(q) if q else None, ngay_resolved)
        return envelope(items, total, page, page_size, ngay=ngay_resolved)
