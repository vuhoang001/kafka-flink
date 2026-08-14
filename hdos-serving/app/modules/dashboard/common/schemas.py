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
    # silver · gold · mock — xem NGUON ở cuối file. Mặc định None (không khai) vì
    # KpiCard còn dùng cho dải KPI của m01/m02; chỉ chỗ nào ĐẶT mới có nhãn, tránh
    # gán bừa "silver" cho card chưa ai kiểm nguồn.
    nguon: str | None = None


class DepartmentBed(ApiModel):
    """Công suất giường của một khoa — dùng cho cả /bed-occupancy lẫn card BOR."""

    name: str
    beds: int = 0
    occupied: int = 0
    type: str | None = None
    bor_pct: float | None = None
    nguon: str | None = None


class Page(ApiModel):
    """Phần envelope chung của mọi endpoint phân trang (các drawer drill-down)."""

    page: int
    page_size: int
    total: int
    total_pages: int


# ── Nhãn nguồn ──────────────────────────────────────────────────────────────
# Ba giá trị, xếp theo đúng thứ tự service thử:
#
#   "silver"  luồng ingest của ta — số thật, của ĐÚNG kỳ mà widget đang nói tới
#   "gold"    mart của partner — số thật nhưng KỲ KHÁC (cộng dồn cả kỳ mart),
#             nên đọc như xu hướng, đừng so với kế hoạch ngày
#   "mock"    hằng số trong `dashboard/data.py` — KHÔNG PHẢI DỮ LIỆU
#
# Vì sao cần khai (14/08/2026): bucket silver trên .66 bị xoá, mọi truy vấn chết,
# và các service giữ mock khi đọc hỏng — dải KPI hiện "1.247 lượt khám hôm nay"
# ngay cạnh "Doanh thu 0". Cả hai đều trông như số thật nên không ai biết cái nào
# hỏng. Mock VẪN GIỮ (màn demo trắng trơn còn tệ hơn), nhưng từ nay mỗi số phải
# tự khai nó đến từ đâu.
NGUON_SILVER = "silver"
NGUON_GOLD = "gold"
NGUON_MOCK = "mock"
