"""HTTP /bed-census."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import BedCensusRepository
from .service import BedCensusService

router = APIRouter()
get_service = service_provider(BedCensusRepository, BedCensusService)


@router.get("/bed-census", response_model=schemas.BedCensusPage)
def bed_census(
    page: int = Query(1, ge=1, description="Trang hiện tại (1-based)"),
    page_size: int = Query(20, ge=1, le=100, description="Số dòng mỗi trang"),
    days: int = Query(14, ge=2, le=90, description="Số ngày census lấy về (mới nhất trước)"),
    svc: BedCensusService = Depends(get_service),
):
    """Xu hướng giường đang dùng theo ngày — drill-down card "Giường đang dùng"."""
    return svc.bed_census(page, page_size, days)
