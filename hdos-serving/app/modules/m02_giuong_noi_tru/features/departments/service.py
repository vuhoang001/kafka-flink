"""Business logic /departments — heatmap giường theo khoa (nguồn: silver ingest).

Số giường & số đang dùng là THẬT (tính từ `fact_giuong_thay_doi` + `dim_giuong_benh`,
xem repository). `gold.with_bor` chỉ tái dùng để gắn `bor_pct` + `type` (thuần công
thức, không đụng nguồn). Silver chưa trả lời thì rơi về cụm mock `shared.DEPTS`.

LƯU Ý: `bed_map` là DỰNG LẠI (n giường đầu = occupied, phần còn lại = free),
KHÔNG phải sơ đồ giường thật — dùng vẽ heatmap tỉ lệ, đừng dùng tìm giường trống cụ thể.
"""

from app.shared import data as shared
from app.shared import gold

from .repository import DepartmentsRepository


class DepartmentsService:
    def __init__(self, repo: DepartmentsRepository):
        self.repo = repo

    def departments(self, name: str | None) -> list[dict]:
        depts = gold.with_bor(self.repo.bed_occupancy_silver()) or gold.with_bor(shared.DEPTS)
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
