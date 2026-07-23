"""Contract /bor-by-department (drill-down card "BOR toàn viện")."""

from pydantic import Field

from ...common.schemas import ApiModel, Page


class BorDepartmentRow(ApiModel):
    name: str
    beds: int = 0
    occupied: int = 0
    free: int = 0
    bor_pct: float = 0
    type: str | None = None
    status: str | None = None  # info / success / warning / critical


class BorByDepartmentPage(Page):
    items: list[BorDepartmentRow] = Field(default_factory=list)
    # Tổng hợp TOÀN VIỆN (không phụ thuộc filter) — để drawer luôn khớp card KPI.
    bor_toan_vien: float | None = None
    tong_giuong: int = 0
    tong_dang_dung: int = 0
    census_date: str | None = None
    # "gold" = số thật từ warehouse, "mock" = fallback. FE gắn nhãn theo cờ này.
    nguon: str = "mock"
