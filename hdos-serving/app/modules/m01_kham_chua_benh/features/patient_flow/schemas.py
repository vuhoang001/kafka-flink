"""Contract /patient-flow (riêng nghiệp vụ này)."""

from pydantic import Field

from ...common.schemas import ApiModel


class PatientFlowStage(ApiModel):
    stage: str
    count: int = 0
    state: str


class PatientFlow(ApiModel):
    stages: list[PatientFlowStage] = Field(default_factory=list)
    avg_tat_minutes: int | None = None
    ngay: str | None = None
    tong: int | None = None
