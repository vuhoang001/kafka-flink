"""HTTP /los-detail."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import LosDetailRepository
from .service import DEFAULT_MIN_CASES, SORTS, LosDetailService

router = APIRouter()
get_service = service_provider(LosDetailRepository, LosDetailService)


@router.get("/los-detail", response_model=schemas.LosDetailPage)
def los_detail(
    page: int = Query(1, ge=1, description="Trang hiện tại (1-based)"),
    page_size: int = Query(20, ge=1, le=100, description="Số dòng mỗi trang"),
    q: str | None = Query(None, description="Tìm theo tên khoa (khớp một phần)"),
    min_cases: int = Query(
        DEFAULT_MIN_CASES, ge=0,
        description="Bỏ khoa có ít hơn N đợt điều trị (trung bình trên vài ca là nhiễu)"),
    sort: str = Query("los", description=f"Sắp xếp: {' · '.join(SORTS)}"),
    svc: LosDetailService = Depends(get_service),
):
    """LOS trung bình từng khoa nội trú — drill-down card "LOS trung bình"."""
    return svc.los_detail(page, page_size, q, min_cases, sort)
