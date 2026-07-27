"""Contract /surgeries (riêng nghiệp vụ này)."""

from pydantic import Field

from ...common.schemas import ApiModel, CaMoRow


class SurgeryCases(ApiModel):
    """Bảng ca mổ + ngữ cảnh của lần lọc (loại nào, khoảng ngày nào)."""

    items: list[CaMoRow] = Field(default_factory=list)
    total: int = 0                  # số dòng TRẢ VỀ (đã cắt theo limit)
    loai: str = "tat_ca"            # tat_ca / tai_bien / tu_vong
    ngay: str | None = None         # ngày báo cáo, ISO
    ngay_label: str | None = None   # "ca có tai biến · 01/07 → 27/07"
