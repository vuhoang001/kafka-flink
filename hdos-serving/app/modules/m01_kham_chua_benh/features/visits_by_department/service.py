"""Business logic /visits-by-department — làm sạch input rồi gọi repo."""

from app.shared import gold

from .repository import VisitsByDepartmentRepository


class VisitsByDepartmentService:
    def __init__(self, repo: VisitsByDepartmentRepository):
        self.repo = repo

    def visits_by_department(self, dept, ngay, limit) -> list[dict]:
        return self.repo.visits_by_department(
            gold.safe_str(dept) if dept else None,
            gold.safe_date(ngay, "ngay"),
            gold.safe_limit(limit, 50))
