"""Business logic /patient-flow-steps."""

from app.shared import gold

from .repository import PatientFlowStepsRepository


class PatientFlowStepsService:
    def __init__(self, repo: PatientFlowStepsRepository):
        self.repo = repo

    def patient_flow_steps(self, ngay, trang_thai) -> list[dict]:
        return self.repo.patient_flow_steps(gold.safe_date(ngay, "ngay"), trang_thai)
