"""HTTP /bor-by-department."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import BorByDepartmentRepository
from .service import SORTS, BorByDepartmentService

router = APIRouter()
get_service = service_provider(BorByDepartmentRepository, BorByDepartmentService)


@router.get("/bor-by-department", response_model=schemas.BorByDepartmentPage)
def bor_by_department(
    page: int = Query(1, ge=1, description="Trang hiện tại (1-based)"),
    page_size: int = Query(20, ge=1, le=100, description="Số dòng mỗi trang"),
    q: str | None = Query(None, description="Tìm theo tên khoa (khớp một phần)"),
    min_bor: float | None = Query(None, ge=0, le=100, description="Chỉ khoa có BOR ≥ N%"),
    sort: str = Query("bor", description=f"Sắp xếp: {' · '.join(SORTS)}"),
    svc: BorByDepartmentService = Depends(get_service),
):
    """BOR từng khoa nội trú tại ngày census — drill-down card "BOR toàn viện"."""
    return svc.bor_by_department(page, page_size, q, min_bor, sort)
