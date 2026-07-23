"""Business logic /inpatients — lọc theo khoa / trạng thái trên dữ liệu mock.

MOCK: tên, điểm NEWS2 và mã ICD đều là bịa (xem repository). Màn hình M02 gắn nhãn
đúng như vậy — đừng để ai đọc bảng này như danh sách bệnh nhân thật.
"""

from fastapi import HTTPException

from app.shared import data as shared

from .repository import InpatientsRepository


class InpatientsService:
    def __init__(self, repo: InpatientsRepository):
        self.repo = repo

    def inpatients(self, dept: str | None, status: str | None) -> list[dict]:
        patients = shared.INPATIENTS
        if dept:
            patients = [p for p in patients if p["dept"] == dept]
        if status:
            patients = [p for p in patients if p["status"] == status.upper()]
        return patients

    def detail(self, mrn: str) -> dict:
        for p in shared.INPATIENTS:
            if p["mrn"] == mrn:
                return p
        raise HTTPException(404, f"Không tìm thấy BN {mrn}")
