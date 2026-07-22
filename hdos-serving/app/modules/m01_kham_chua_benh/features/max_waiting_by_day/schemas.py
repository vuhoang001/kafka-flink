"""Contract /max-waiting-by-day (riêng nghiệp vụ này)."""

from pydantic import Field

from ...common.schemas import ApiModel, Page


class MaxWaitingRow(ApiModel):
    ma_benh_nhan: str | None = None
    ten_benh_nhan: str | None = None
    ten_phong_ban: str | None = None
    trang_thai_kham_desc: str | None = None
    ngay: str | None = None
    so_phut_cho: int | None = None


class MaxWaitingByDayPage(Page):
    items: list[MaxWaitingRow] = Field(default_factory=list)
    from_: str | None = Field(default=None, alias="from")
    to: str | None = None
