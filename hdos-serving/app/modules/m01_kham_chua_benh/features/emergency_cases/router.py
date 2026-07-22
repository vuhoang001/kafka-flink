"""HTTP /emergency-cases."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import EmergencyCasesRepository
from .service import EmergencyCasesService

router = APIRouter()
get_service = service_provider(EmergencyCasesRepository, EmergencyCasesService)


@router.get("/emergency-cases", response_model=list[schemas.EmergencyCase])
def emergency_cases(
    triage: str | None = Query(None, deprecated=True,
                               description="KHÔNG CÒN TÁC DỤNG — HIS Việt Nam không phân loại P1/P2/P3"),
    ngay: str | None = Query(None, description="Ngày YYYY-MM-DD; bỏ trống = ngày mới nhất"),
    limit: int = Query(50, ge=1, le=500),
    svc: EmergencyCasesService = Depends(get_service),
):
    """Ca cấp cứu trong ngày (mart) — shape cũ: id/patient/doctor/waiting/status."""
    return svc.emergency_cases(ngay, limit)
