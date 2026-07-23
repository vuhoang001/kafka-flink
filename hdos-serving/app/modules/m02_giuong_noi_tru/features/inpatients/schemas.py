"""Contract /inpatients."""

from ...common.schemas import ApiModel


class InpatientRow(ApiModel):
    name: str
    mrn: str
    dept: str
    bed: str
    admitted: str
    alos: int = 0
    news2: int = 0
    status: str            # CRITICAL / SEPSIS / OK / DISCHARGE
    icd: str | None = None
    pathway: str | None = None
