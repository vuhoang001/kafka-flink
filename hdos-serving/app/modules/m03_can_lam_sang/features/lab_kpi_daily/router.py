"""HTTP /lab/kpi-daily."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import LabKpiDailyRepository
from .service import LabKpiDailyService

router = APIRouter()
get_service = service_provider(LabKpiDailyRepository, LabKpiDailyService)


# KHÔNG exclude_none ở đây (khác /lab/kpis): `tat_phut_tb` NULL là dữ liệu THẬT —
# ngày đó không tính được TAT. Cắt key đi thì FE không phân biệt được "không có số"
# với "cột không tồn tại", và biểu đồ sẽ thiếu điểm thay vì hiện khoảng trống.
@router.get("/lab/kpi-daily", response_model=list[schemas.LabKpiDaily])
def lab_kpi_daily(
    limit: int = Query(30, ge=1, le=365, description="Số ngày gần nhất"),
    svc: LabKpiDailyService = Depends(get_service),
):
    """Số xét nghiệm + TAT trung bình theo ngày — gold mart thật, mới nhất trước."""
    return svc.daily(limit)
