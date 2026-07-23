"""Contract /departments — khoa + sơ đồ giường dựng lại."""

from pydantic import Field

from ...common.schemas import ApiModel, DepartmentBed


class BedCell(ApiModel):
    bed_no: int
    state: str  # "occupied" | "free"


class DepartmentWithBedMap(DepartmentBed):
    bed_map: list[BedCell] = Field(default_factory=list)
