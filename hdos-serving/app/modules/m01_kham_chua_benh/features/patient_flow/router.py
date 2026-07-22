"""HTTP /patient-flow."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import PatientFlowRepository
from .service import PatientFlowService

router = APIRouter()
get_service = service_provider(PatientFlowRepository, PatientFlowService)


@router.get("/patient-flow", response_model=schemas.PatientFlow)
def patient_flow(
    ngay: str | None = Query(None, description="Ngày YYYY-MM-DD; bỏ trống = ngày mới nhất"),
    svc: PatientFlowService = Depends(get_service),
):
    """Dòng chảy bệnh nhân — 3 trạng thái khám thật từ mart flow_daily."""
    return svc.patient_flow(ngay)
