"""Business logic /los-by-department — làm sạch input rồi giao cho repository."""

from app.shared import gold

from .repository import LosByDepartmentRepository


class LosByDepartmentService:
    def __init__(self, repo: LosByDepartmentRepository):
        self.repo = repo

    def los_by_department(self, dept, inpatient_only, min_cases) -> list[dict]:
        return self.repo.los_by_department(
            gold.safe_str(dept) if dept else None, inpatient_only, min_cases)
