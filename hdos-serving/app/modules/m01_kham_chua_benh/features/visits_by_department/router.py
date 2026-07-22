"""HTTP /visits-by-department."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import VisitsByDepartmentRepository
from .service import VisitsByDepartmentService

router = APIRouter()
get_service = service_provider(VisitsByDepartmentRepository, VisitsByDepartmentService)


@router.get("/visits-by-department", response_model=list[schemas.VisitByDepartment])
def visits_by_department(
    dept: str | None = Query(None, description="Lọc theo tên khoa (khớp một phần, không phân biệt hoa thường)"),
    ngay: str | None = Query(None, description="Ngày YYYY-MM-DD; bỏ trống = ngày mới nhất"),
    limit: int = Query(50, ge=1, le=500),
    svc: VisitsByDepartmentService = Depends(get_service),
):
    """Lượt khám theo khoa (mart). doanh_thu/phan_bhyt: mart không có → null."""
    return svc.visits_by_department(dept, ngay, limit)
