"""HTTP /patient-flow-steps."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import PatientFlowStepsRepository
from .service import PatientFlowStepsService

router = APIRouter()
get_service = service_provider(PatientFlowStepsRepository, PatientFlowStepsService)


@router.get("/patient-flow-steps", response_model=list[schemas.PatientFlowStep])
def patient_flow_steps(
    ngay: str | None = Query(
        None, description="Lọc theo ngày đăng ký khám (YYYY-MM-DD). Bỏ trống = toàn bộ."),
    svc: PatientFlowStepsService = Depends(get_service),
):
    """Phân bố lượt khám theo BƯỚC hiện tại của quy trình (mốc time_* xa nhất đã đạt).
    Trả [{buoc, so_luot, ty_le_pct}] — dùng vẽ pie/donut dòng chảy bệnh nhân."""
    return svc.patient_flow_steps(ngay)
