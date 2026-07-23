"""Contract /bed-census (drill-down card "Giường đang dùng")."""

from pydantic import Field

from ...common.schemas import ApiModel, Page


class BedCensusRow(ApiModel):
    ngay: str
    tong_giuong: int = 0
    dang_dung: int = 0
    trong: int = 0
    bor_pct: float = 0
    nhap_vien: int | None = None
    xuat_vien: int | None = None
    # Chênh lệch số giường đang dùng so với NGÀY LIỀN TRƯỚC (null ở dòng cũ nhất).
    thay_doi: int | None = None


class BedCensusPage(Page):
    items: list[BedCensusRow] = Field(default_factory=list)
    tong_giuong: int = 0
    census_date: str | None = None
    nguon: str = "mock"
