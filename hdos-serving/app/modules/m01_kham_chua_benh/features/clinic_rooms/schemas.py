"""Contract /clinic-rooms (riêng nghiệp vụ này)."""

from ...common.schemas import ApiModel


class ClinicRoom(ApiModel):
    room: str
    wait_minutes: int | None = None
    waiting_patients: int = 0
    status: str
