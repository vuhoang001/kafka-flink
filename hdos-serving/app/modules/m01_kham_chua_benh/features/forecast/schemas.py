"""Contract /forecast (riêng nghiệp vụ này)."""

from pydantic import Field

from ...common.schemas import ApiModel


class Forecast(ApiModel):
    hourly: list = Field(default_factory=list)
    peak_hour: str | None = None
    is_mock: bool = True
