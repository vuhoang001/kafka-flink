"""HTTP /lab/critical-values."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import CriticalValuesRepository
from .service import CriticalValuesService

router = APIRouter()
get_service = service_provider(CriticalValuesRepository, CriticalValuesService)


@router.get("/lab/critical-values", response_model=list[schemas.CriticalValue])
def critical_values(
    limit: int = Query(50, ge=1, le=500, description="Số dòng tối đa"),
    svc: CriticalValuesService = Depends(get_service),
):
    """Kết quả XN ở ngưỡng nguy kịch đã trả trong ngày báo cáo — số THẬT từ silver."""
    return svc.critical_values(limit)
