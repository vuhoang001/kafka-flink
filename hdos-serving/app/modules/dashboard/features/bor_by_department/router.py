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
    type: str | None = Query(
        None, description="Nhóm khoa: critical / ob / peds / cardio / onco / neuro / ortho / surg / med"),
    min_bor: float | None = Query(None, ge=0, le=100, description="Chỉ khoa có BOR ≥ N%"),
    max_bor: float | None = Query(
        None, ge=0, le=100, description="Chỉ khoa có BOR ≤ N% (tìm khoa đang trống nhiều)"),
    sort: str = Query("bor", description=f"Sắp xếp: {' · '.join(SORTS)}"),
    svc: BorByDepartmentService = Depends(get_service),
):
    """BOR từng khoa nội trú — drill-down tile "BOR toàn viện".

    Dải tổng hợp là TOÀN VIỆN (không theo filter) nên luôn khớp con số trên tile.
    """
    return svc.bor_by_department(page, page_size, q, type, min_bor, max_bor, sort)
