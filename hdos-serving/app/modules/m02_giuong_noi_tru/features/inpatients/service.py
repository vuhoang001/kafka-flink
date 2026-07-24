"""Business logic /inpatients — danh sách BN nội trú từ silver.

Lọc theo TÊN bệnh nhân làm ở front-end (client-side, tức thì), nên service chỉ
trả nguyên danh sách repo tính ra.
"""

from .repository import InpatientsRepository


class InpatientsService:
    def __init__(self, repo: InpatientsRepository):
        self.repo = repo

    def inpatients(self) -> list[dict]:
        return self.repo.inpatients_silver()
