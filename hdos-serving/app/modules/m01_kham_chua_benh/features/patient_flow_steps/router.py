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
    trang_thai: int | None = Query(
        None, ge=1, le=3,
        description="Lọc trạng thái khám: 1 Đang chờ · 2 Đang khám · 3 Đã khám. Bỏ trống = tất cả."),
    svc: PatientFlowStepsService = Depends(get_service),
):
    """Phân bố lượt khám theo BƯỚC hiện tại của quy trình (mốc time_* xa nhất đã đạt),
    nhóm thêm theo trạng thái khám. Trả [{trang_thai_kham_id, buoc, so_luot, ty_le_pct}]."""
    return svc.patient_flow_steps(ngay, trang_thai)
