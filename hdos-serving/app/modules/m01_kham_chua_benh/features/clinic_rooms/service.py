"""Business logic /clinic-rooms — tính status theo ngưỡng; fallback mock."""

from app.shared import gold

from ... import data
from .repository import ClinicRoomsRepository


class ClinicRoomsService:
    def __init__(self, repo: ClinicRoomsRepository):
        self.repo = repo

    def clinic_rooms(self, ngay) -> list[dict]:
        rows = self.repo.clinic_rooms(gold.safe_date(ngay, "ngay"))
        if rows is None:
            return data.CLINIC_ROOMS
        for r in rows:
            cho = r["wait_minutes"]
            r["status"] = "normal" if not cho else "over" if cho > 30 else "warn" if cho > 15 else "normal"
        return rows
