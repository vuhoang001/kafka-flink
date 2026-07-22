"""Business logic /emergency-cases — làm sạch input rồi gọi repo."""

from app.shared import gold

from .repository import EmergencyCasesRepository


class EmergencyCasesService:
    def __init__(self, repo: EmergencyCasesRepository):
        self.repo = repo

    def emergency_cases(self, ngay, limit) -> list[dict]:
        return self.repo.emergency_cases(gold.safe_date(ngay, "ngay"), gold.safe_limit(limit, 50))
