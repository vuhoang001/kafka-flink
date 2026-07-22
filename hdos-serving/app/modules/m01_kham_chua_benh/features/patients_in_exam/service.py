"""Business logic /patients-in-exam — làm sạch input + đóng gói envelope."""

from app.shared import gold

from ...common.pagination import envelope
from .repository import PatientsInExamRepository


class PatientsInExamService:
    def __init__(self, repo: PatientsInExamRepository):
        self.repo = repo

    def patients_in_exam(self, page, page_size, trang_thai, q, ngay) -> dict:
        ngay_resolved = gold.safe_date(ngay, "ngay") if ngay else None
        items, total = self.repo.patients_in_exam(
            page_size, (page - 1) * page_size, trang_thai,
            gold.safe_str(q) if q else None, ngay_resolved)
        return envelope(items, total, page, page_size, ngay=ngay_resolved)
