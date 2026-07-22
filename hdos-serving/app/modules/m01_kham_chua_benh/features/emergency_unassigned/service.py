"""Business logic /emergency-unassigned — làm sạch input + envelope phân trang."""

from app.shared import gold

from ...common.pagination import envelope
from .repository import EmergencyUnassignedRepository


class EmergencyUnassignedService:
    def __init__(self, repo: EmergencyUnassignedRepository):
        self.repo = repo

    def emergency_unassigned(self, page, page_size, q) -> dict:
        items, total = self.repo.emergency_unassigned(
            page_size, (page - 1) * page_size, gold.safe_str(q) if q else None)
        return envelope(items, total, page, page_size)
