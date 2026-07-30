"""Contract /hai."""

from pydantic import Field

from ...common.schemas import ApiModel, ChiTieuKsnkRow


class HaiChart(ApiModel):
    """Biểu đồ KSNK của một kỳ — mỗi chỉ tiêu một cột, kèm đường ngưỡng.

    `items[].ty_le` là trục chính (đối chiếu `nguong`), `items[].diem` là điểm tự
    đánh giá thang 1–5 — HAI THANG KHÁC NHAU, không vẽ chung một trục.
    """

    items: list[ChiTieuKsnkRow] = Field(default_factory=list)
    ma_ky: str | None = None
    ky_label: str | None = None
    diem_toi_da: int | None = None
