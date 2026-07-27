"""Contract /operating-rooms (riêng nghiệp vụ này)."""

from pydantic import Field

from ...common.schemas import ApiModel


class OperatingRoom(ApiModel):
    """Một phòng mổ vật lý + việc đang diễn ra trong đó (nếu có)."""

    ma_phong_mo: str
    ten_phong_mo: str
    trang_thai: str                     # Đang mổ / Vệ sinh / Sẵn sàng
    # Cờ tách riêng thay vì để FE so chuỗi `trang_thai == "Đang mổ"`: so chuỗi
    # tiếng Việt là thứ vỡ ngay khi danh mục đổi cách viết hoa.
    dang_mo: bool = False
    # 5 trường dưới chỉ có giá trị khi `dang_mo` — phòng trống thì None.
    ten_dich_vu: str | None = None
    benh_nhan: str | None = None
    bac_si_chinh: str | None = None
    bat_dau: str | None = None          # ISO datetime
    con_lai_phut: int | None = None     # ÂM = đã quá giờ chuẩn
    con_lai_label: str | None = None    # "còn ~45 phút" / "quá 12 phút so với giờ chuẩn"


class OperatingRooms(ApiModel):
    rooms: list[OperatingRoom] = Field(default_factory=list)
    ngay: str | None = None             # ngày báo cáo, ISO
    ngay_label: str | None = None       # "ngày 27/07" — FE hiện thẳng
