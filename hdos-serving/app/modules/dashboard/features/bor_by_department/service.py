"""Business logic /bor-by-department — BOR từng khoa, lọc & sắp xếp, kèm tổng toàn viện.

Tổng hợp (`bor_toan_vien`, `tong_giuong`, `tong_dang_dung`) tính trên TOÀN BỘ khoa
nội trú, KHÔNG theo filter — cùng nguyên tắc `m02/features/bor_by_department`.

BOR đi qua `gold.with_bor` (chặn chia 0, kẹp trần 100%) và `gold.bor_toan_vien`, đúng
hai hàm mà card KPI và biểu đồ dùng, nên ba chỗ không thể lệch công thức.

Lọc bằng Python: danh mục khoa nội trú chỉ vài chục dòng, đẩy WHERE động xuống SQL
chỉ tốn thêm một round-trip mà không nhanh hơn — và nếu lọc dưới SQL thì phần tổng
hợp toàn viện lại phải hỏi thêm một câu nữa, mở đường cho hai con số lệch nhau.
"""

from app.shared import gold

from ...common.departments import dept_type
from ...common.pagination import paginate
from ...common.status import bor_row_status
from .repository import BorByDepartmentRepository

# Mặc định `bor`: khoa căng nhất lên đầu — đó là câu hỏi người ta mở drawer để trả lời.
SORTS = {
    "bor": lambda r: -r["bor_pct"],
    "free": lambda r: -r["free"],
    "beds": lambda r: -r["beds"],
    "occupied": lambda r: -r["occupied"],
    "name": lambda r: r["name"],
}


class BorByDepartmentService:
    def __init__(self, repo: BorByDepartmentRepository):
        self.repo = repo

    def bor_by_department(self, page, page_size, q, type, min_bor, max_bor, sort) -> dict:
        depts = gold.with_bor(
            [{**d, "type": d.get("type") or dept_type(d.get("name"))}
             for d in self.repo.bed_occupancy()]
        )
        rows = [
            {**d,
             # Khoa kê giường tạm có thể occupied > beds → giường trống âm là vô
             # nghĩa, kẹp về 0 (bor_pct đã được with_bor kẹp trần 100%).
             "free": max((d.get("beds") or 0) - (d.get("occupied") or 0), 0),
             "status": bor_row_status(d["bor_pct"])}
            for d in depts
        ]

        tong_giuong = sum(d.get("beds") or 0 for d in depts)
        tong_dung = sum(d.get("occupied") or 0 for d in depts)

        if q:
            needle = q.lower()
            rows = [r for r in rows if needle in r["name"].lower()]
        if type:
            rows = [r for r in rows if r["type"] == type.lower()]
        if min_bor is not None:
            rows = [r for r in rows if r["bor_pct"] >= min_bor]
        if max_bor is not None:
            rows = [r for r in rows if r["bor_pct"] <= max_bor]
        rows.sort(key=SORTS.get(sort, SORTS["bor"]))

        return paginate(
            rows, page, page_size,
            bor_toan_vien=gold.bor_toan_vien(depts),
            tong_giuong=tong_giuong,
            tong_dang_dung=tong_dung,
            tong_trong=max(tong_giuong - tong_dung, 0),
            so_khoa=len(depts),
            nguon="silver",
        )
