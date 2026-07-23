"""Business logic /departments — heatmap giường theo khoa.

LƯU Ý: `bed_map` là DỰNG LẠI (n giường đầu = occupied, phần còn lại = free),
KHÔNG phải sơ đồ giường thật. HIS có `bedid` nhưng gold chưa map số hiệu giường →
không biết giường số mấy đang có người. Dùng để vẽ heatmap tỉ lệ, đừng dùng để
tìm giường trống cụ thể.
"""

from app.shared import data as shared
from app.shared import gold

from .repository import DepartmentsRepository


class DepartmentsService:
    def __init__(self, repo: DepartmentsRepository):
        self.repo = repo

    def departments(self, name: str | None) -> list[dict]:
        depts = gold.with_bor(self.repo.bed_occupancy()) or gold.with_bor(shared.DEPTS)
        if name:
            # Khớp MỘT PHẦN: tên khoa thật là "Khoa Sản đẻ", so khớp chính xác với
            # "Sản" sẽ ra rỗng → filter vô dụng trên dữ liệu thật.
            depts = [d for d in depts if name.lower() in d["name"].lower()]
        return [
            {**d, "bed_map": [
                {"bed_no": i + 1, "state": "occupied" if i < d["occupied"] else "free"}
                for i in range(d["beds"])
            ]}
            for d in depts
        ]
