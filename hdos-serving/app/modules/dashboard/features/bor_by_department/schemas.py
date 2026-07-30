"""Contract /bor-by-department — drill-down của tile "BOR toàn viện" (spec 7)."""

from pydantic import Field

from ...common.schemas import ApiModel, DepartmentBed, Page


class BorDepartmentRow(DepartmentBed):
    free: int = 0
    status: str | None = None   # info / success / warning / critical


class BorByDepartmentPage(Page):
    items: list[BorDepartmentRow] = Field(default_factory=list)
    # ── Tổng hợp TOÀN VIỆN, KHÔNG theo filter ───────────────────────────────
    # Mở drawer từ tile "BOR toàn viện 78%" thì con số tổng trong drawer phải là
    # 78%, kể cả khi đang gõ tìm một khoa.
    bor_toan_vien: float | None = None
    tong_giuong: int = 0
    tong_dang_dung: int = 0
    tong_trong: int = 0
    so_khoa: int = 0
    nguon: str = "silver"
