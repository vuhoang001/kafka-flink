"""Contract /emergency-cases (riêng nghiệp vụ này)."""

from ...common.schemas import ApiModel


class EmergencyCase(ApiModel):
    id: str
    patient: str | None = None
    doctor: str | None = None
    triage: str | None = None
    waiting: str | None = None
    status: str
