"""Contract /revenue-breakdown — "Biểu đồ phân loại doanh thu" (spec 23–25).

Ba sub chỉ số của spec map thẳng vào ba trường:
  • "Đối tượng phân loại" → ten_doi_tuong (BHYT · Viện phí · Dịch vụ · BH tư nhân)
  • "Doanh thu"           → doanh_thu (VND)
  • "Tỷ lệ doanh thu"     → ty_le_pct

Envelope có `nguon` vì ba bảng doanh thu mà spec đặt tên chưa tồn tại trong
`contract/ingest_tables.json` — người xem cần biết con số đang đến từ đâu thay vì
đoán. Xem `ExecutiveSources` và repository của slice này.
"""

from pydantic import Field

from ...common.schemas import ApiModel


class RevenueObjectRow(ApiModel):
    ten_doi_tuong: str
    doanh_thu: float = 0
    ty_le_pct: float = 0


class RevenueBreakdown(ApiModel):
    items: list[RevenueObjectRow] = Field(default_factory=list)
    tong_doanh_thu: float = 0
    # "silver" = fact_thu_ngan (nguồn spec yêu cầu) · "gold" = mart partner như màn
    # M06 · "mock" = chưa đọc được gì. Front-end gắn nhãn theo cờ này.
    nguon: str = "mock"
