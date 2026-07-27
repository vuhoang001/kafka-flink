"""Contract /supplies (riêng nghiệp vụ này)."""

from pydantic import Field

from ...common.schemas import ApiModel


class SupplyItem(ApiModel):
    """Một mặt hàng vật tư đã dùng trong khoảng ngày.

    KHÔNG có `stock_pct` / trạng thái tồn kho — xem service: đây là số ĐÃ DÙNG,
    mức tồn thuộc M07.
    """

    ma_vat_tu: str
    ten_vat_tu: str
    nhom_vat_tu: str | None = None   # Dụng cụ / Tiêu hao / Cấy ghép
    don_vi: str | None = None        # Cái / Bộ / Chiếc
    so_luong: int = 0                # tổng đã dùng
    so_ca: int = 0                   # trên bao nhiêu ca mổ


class OrSupplies(ApiModel):
    items: list[SupplyItem] = Field(default_factory=list)
    tong_dong: int = 0
    ngay: str | None = None
    ngay_label: str | None = None    # "ngày 27/07" / "01/07 → 27/07"
