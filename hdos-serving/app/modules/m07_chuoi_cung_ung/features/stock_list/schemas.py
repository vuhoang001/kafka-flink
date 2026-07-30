"""Contract /inventory."""

from pydantic import Field

from ...common.schemas import ApiModel, MatHangRow


class ChipDem(ApiModel):
    """Số của 4 chip lọc. Ba chip sau CỘNG LẠI đúng bằng `tat_ca` — bất biến này
    là thứ để phát hiện câu đếm sai; lệch một đơn vị là có mặt hàng rơi khỏi mọi
    nhánh CASE (thường do `sl_ton_min` NULL)."""

    tat_ca: int = 0
    het_kho: int = 0
    sap_het: int = 0
    du: int = 0


class KhoOption(ApiModel):
    ma_kho: str
    ten_kho: str | None = None


class BoLocCoSan(ApiModel):
    """Giá trị có THẬT trong dữ liệu để dựng dropdown — FE không hard-code."""

    phan_loai: list[str] = Field(default_factory=list)
    kho: list[KhoOption] = Field(default_factory=list)


class InventoryList(ApiModel):
    """Bảng tồn kho + ngữ cảnh của lần lọc.

    ⚠️ `total` là TỔNG SỐ BẢN GHI KHỚP BỘ LỌC, KHÔNG phải số dòng của trang hiện
    tại (`len(items)`). Đó là mẫu số của phân trang; lấy nhầm thì trang 1 báo
    "20 mã" trong khi bộ lọc khớp 37.
    """

    items: list[MatHangRow] = Field(default_factory=list)
    total: int = 0                      # tổng bản ghi KHỚP BỘ LỌC
    limit: int = 20                     # cỡ trang đang dùng
    offset: int = 0                     # vị trí bắt đầu của trang
    dem: ChipDem = Field(default_factory=ChipDem)
    trang_thai: str | None = None       # bộ lọc đang bật: OUT / LOW / OK / None
    loc: dict = Field(default_factory=dict)   # các bộ lọc khác đang bật
    bo_loc_co_san: BoLocCoSan = Field(default_factory=BoLocCoSan)
    ngay_chot: int | None = None        # YYYYMMDD
    ngay_label: str | None = None       # "kho chốt 27/07"
