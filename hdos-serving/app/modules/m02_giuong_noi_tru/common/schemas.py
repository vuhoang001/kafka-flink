"""Pydantic models DÙNG CHUNG giữa nhiều nghiệp vụ m02.

Chỉ đặt ở đây những model bị CHIA SẺ (vd KpiCard, DepartmentBed dùng cho cả
/departments lẫn /bor-by-department). Model riêng của một nghiệp vụ đặt trong
`features/<ten>/schemas.py`.
"""

from pydantic import BaseModel, ConfigDict


class ApiModel(BaseModel):
    """Base: giữ trường phụ (extra) để không cắt dữ liệu repo trả kèm."""

    model_config = ConfigDict(extra="allow")


class KpiCard(ApiModel):
    label: str
    # Card "Giường đang dùng" trả chuỗi ghép ("546/769") nên value nhận cả str.
    value: int | float | str = 0
    trend: str | None = None
    status: str | None = None
    unit: str | None = None


class DepartmentBed(ApiModel):
    """Công suất giường của một khoa tại ngày census."""

    name: str
    beds: int = 0
    occupied: int = 0
    type: str | None = None
    bor_pct: float | None = None


class Page(ApiModel):
    """Phần envelope chung của mọi endpoint phân trang."""

    page: int
    page_size: int
    total: int
    total_pages: int
