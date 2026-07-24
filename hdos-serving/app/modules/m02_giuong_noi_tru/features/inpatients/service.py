"""Business logic /inpatients — danh sách BN nội trú từ silver.

Lọc theo khoa / trạng thái / cờ nguy kịch làm ngay trên danh sách repo trả về
(Python, giống `bor_by_department`) — data nhỏ nên rẻ và tránh nối chuỗi SQL từ
input người dùng. Lọc theo TÊN bệnh nhân vẫn để front-end làm (tức thì).
"""

from .repository import InpatientsRepository


class InpatientsService:
    def __init__(self, repo: InpatientsRepository):
        self.repo = repo

    def inpatients(
        self,
        khoa: str | None = None,
        trang_thai: str | None = None,
        nguy_kich: bool | None = None,
    ) -> list[dict]:
        rows = self.repo.inpatients_silver()

        if khoa:
            # Khớp MỘT PHẦN, không phân biệt hoa/thường — gõ "nội" ra "Nội tổng hợp".
            needle = khoa.strip().lower()
            rows = [r for r in rows if needle in (r["ten_phong_ban"] or "").lower()]

        if trang_thai:
            # Khớp ĐÚNG (không phân biệt hoa/thường) vì đây là danh mục đóng.
            want = trang_thai.strip().lower()
            rows = [r for r in rows if (r["ten_trang_thai_dt"] or "").lower() == want]

        if nguy_kich is not None:
            rows = [r for r in rows if bool(r["is_nguy_kich"]) == nguy_kich]

        return rows
