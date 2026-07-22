"""Contract /emergency-unassigned — ca cấp cứu CHƯA phân công bác sĩ (phân trang)."""

from pydantic import Field

from ...common.schemas import ApiModel, Page


class EmergencyUnassignedItem(ApiModel):
    so_kham_benh_id: str
    benh_nhan_ma: str | None = None
    benh_nhan_ten: str | None = None
    ma_nhan_vien: str | None = None          # null = chưa phân công
    so_phut_cho: int | None = None           # date_diff('minute', đăng ký, bắt đầu)
    time_dang_ky_kham: str | None = None
    time_bat_dau_kham: str | None = None


class EmergencyUnassignedPage(Page):
    items: list[EmergencyUnassignedItem] = Field(default_factory=list)
