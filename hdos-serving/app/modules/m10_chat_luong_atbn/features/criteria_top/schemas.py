"""Contract /byt-criteria."""

from pydantic import Field

from ...common.schemas import ApiModel, TieuChiRow


class CriteriaTop(ApiModel):
    """Top N tiêu chí cần cải thiện + nhãn kỳ.

    Có `ma_ky`/`ky_label` nên giao diện luôn nói được đang vẽ quý nào — kỳ đang
    chấm dở và kỳ đã chốt nhìn giống hệt nhau nếu thiếu nhãn.
    """

    items: list[TieuChiRow] = Field(default_factory=list)
    ma_ky: str | None = None
    ky_label: str | None = None
    limit: int = 10
