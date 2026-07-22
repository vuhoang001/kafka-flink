"""Business logic /silver/visits-by-department."""

from app.shared import gold

from .repository import SilverVisitsByDepartmentRepository


class SilverVisitsByDepartmentService:
    def __init__(self, repo: SilverVisitsByDepartmentRepository):
        self.repo = repo

    def silver_visits_by_department(self, ngay, limit) -> list[dict]:
        return self.repo.silver_visits_by_department(gold.safe_date(ngay, "ngay"), gold.safe_limit(limit, 50))
