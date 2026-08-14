"""Business logic /bed-occupancy — công suất giường từng khoa nội trú.

BOR tính qua `gold.with_bor` chứ không tự chia ở đây: hàm đó đã chặn chia 0 và KẸP
TRẦN 100% (khoa kê giường tạm thì occupied > beds là có thật — để nguyên sẽ ra BOR
130% trông như bug). Card "BOR toàn viện" cũng đi qua đúng hàm đó, nên hai widget
không thể lệch công thức.

`type` được gán TRƯỚC khi gọi `with_bor` để hàm đó không dùng `_dept_type` nội bộ
của nó: `_dept_type` ánh xạ tên khoa của warehouse partner, còn tên ở đây đến từ
silver `dim_phong_ban` — xem `common/departments.py`.

Lọc bằng Python, không đẩy xuống SQL: danh mục khoa nội trú chỉ vài chục dòng, thêm
WHERE động vào SQL chỉ tốn một round-trip nữa mà không nhanh hơn — và giữ được đúng
hành vi cũ của endpoint.
"""

from app.shared import data as shared
from app.shared import gold

from ...common.departments import dept_type
from ...common.schemas import NGUON_MOCK, NGUON_SILVER
from ...common.status import bor_row_status
from .repository import BedOccupancyRepository


class BedOccupancyService:
    def __init__(self, repo: BedOccupancyRepository):
        self.repo = repo

    def bed_occupancy(
        self,
        dept: str | None = None,
        type: str | None = None,
        min_bor: int | None = None,
    ) -> list[dict]:
        # Silver chưa nạp / Trino chưa trả lời → giữ mock để màn demo không trắng.
        #
        # `shared.DEPTS` là 8 khoa hằng số với 24/60/50/40/30/25 giường — con số
        # tròn trịa, BOR 64–92%, nhìn y như số thật. Ngày bucket silver trên .66 bị
        # xoá, biểu đồ này vẫn vẽ đủ 8 cột trong khi bệnh viện thật chỉ có 50 giường.
        # Nên mỗi dòng phải mang `nguon` — mock vẫn giữ, nhưng hết ẩn danh.
        silver = self.repo.bed_occupancy()
        nguon = NGUON_SILVER if silver else NGUON_MOCK
        rows = gold.with_bor(
            [{**d, "type": d.get("type") or dept_type(d.get("name"))}
             for d in (silver or shared.DEPTS)]
        )
        rows = [
            {**r,
             # Khoa kê giường tạm có thể occupied > beds → giường trống âm là vô
             # nghĩa, kẹp về 0 (bor_pct đã được with_bor kẹp trần 100%).
             "free": max((r.get("beds") or 0) - (r.get("occupied") or 0), 0),
             "status": bor_row_status(r["bor_pct"]),
             "nguon": nguon}
            for r in rows
        ]

        if dept:
            needle = dept.lower()
            rows = [r for r in rows if needle in r["name"].lower()]
        if type:
            rows = [r for r in rows if r["type"] == type.lower()]
        if min_bor is not None:
            rows = [r for r in rows if r["bor_pct"] >= min_bor]
        return rows
