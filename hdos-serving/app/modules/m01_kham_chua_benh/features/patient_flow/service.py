"""Business logic /patient-flow — dựng stages + tổng; fallback mock."""

from app.shared import gold

from ... import data
from .repository import PatientFlowRepository

_STATE = {1: "warn", 2: "pending", 3: "done"}


class PatientFlowService:
    def __init__(self, repo: PatientFlowRepository):
        self.repo = repo

    def patient_flow(self, ngay) -> dict:
        rows = self.repo.patient_flow(gold.safe_date(ngay, "ngay"))
        if not rows:
            return {"stages": data.PATIENT_FLOW, "avg_tat_minutes": 23}
        return {
            "ngay": rows[0]["ngay"],
            "tong": sum(r["count"] for r in rows),
            "avg_tat_minutes": None,
            "stages": [{"stage": r["stage"], "count": r["count"],
                        "state": _STATE.get(r["trang_thai_kham_id"], "pending")} for r in rows],
        }
