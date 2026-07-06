from fastapi import APIRouter

from app.shared import data as shared
from . import data

router = APIRouter(prefix="/api/v1/m18", tags=["M18 · Clinical Pathway"])


@router.get("/kpis")
def kpis():
    return data.KPIS


@router.get("/pathways")
def pathways():
    """Thư viện pathway chuẩn quốc tế (compliance + outcome)."""
    return shared.PATHWAYS


@router.get("/active-case")
def active_case():
    """Case đang active: STEMI — timeline realtime."""
    return data.ACTIVE_CASE


@router.get("/compliance-by-group")
def compliance_by_group():
    """Compliance theo nhóm bệnh."""
    return data.COMPLIANCE_BY_GROUP


@router.get("/outcomes")
def outcomes():
    """Outcome improvement YoY."""
    return {"improvements": data.OUTCOMES, "value_created": data.OUTCOME_VALUE}
