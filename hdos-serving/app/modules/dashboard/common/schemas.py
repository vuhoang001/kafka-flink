"""Pydantic models DÙNG CHUNG giữa nhiều nghiệp vụ Executive Dashboard.

Chỉ đặt ở đây những model bị CHIA SẺ. Model riêng của một nghiệp vụ đặt trong
`features/<ten>/schemas.py`.
"""

from pydantic import BaseModel, ConfigDict


class ApiModel(BaseModel):
    """Base: giữ trường phụ (extra) để không cắt dữ liệu repo trả kèm."""

    model_config = ConfigDict(extra="allow")


class KpiCard(ApiModel):
    """Một tile trên dải KPI.

    `value` nhận cả str vì card "Doanh thu" có thể trả chuỗi ghép, và vì các
    endpoint KPI của m01/m02 đã gửi composite ("546/769") — front-end parse
    `z.union([z.number(), z.string()])` nên giữ đúng khuôn đó ở đây.
    """

    label: str
    value: int | float | str = 0
    trend: str | None = None
    status: str | None = None
    unit: str | None = None


class DepartmentBed(ApiModel):
    """Công suất giường của một khoa — dùng cho cả /bed-occupancy lẫn card BOR."""

    name: str
    beds: int = 0
    occupied: int = 0
    type: str | None = None
    bor_pct: float | None = None


class Page(ApiModel):
    """Phần envelope chung của mọi endpoint phân trang (các drawer drill-down)."""

    page: int
    page_size: int
    total: int
    total_pages: int
