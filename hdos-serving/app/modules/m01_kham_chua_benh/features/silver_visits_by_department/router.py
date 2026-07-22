"""HTTP /silver/visits-by-department."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import SilverVisitsByDepartmentRepository
from .service import SilverVisitsByDepartmentService

router = APIRouter()
get_service = service_provider(SilverVisitsByDepartmentRepository, SilverVisitsByDepartmentService)


@router.get("/silver/visits-by-department", response_model=list[schemas.VisitByDepartment])
def silver_visits_by_department(
    ngay: str | None = Query(None, description="Ngày YYYY-MM-DD; bỏ trống = ngày mới nhất"),
    limit: int = Query(50, ge=1, le=500),
    svc: SilverVisitsByDepartmentService = Depends(get_service),
):
    """Lượt khám theo khoa — join fact silver × dim_phong_ban silver."""
    return svc.silver_visits_by_department(ngay, limit)
