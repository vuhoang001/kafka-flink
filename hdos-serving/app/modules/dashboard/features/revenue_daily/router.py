"""HTTP /revenue-daily."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import RevenueDailyRepository
from .service import SORTS, RevenueDailyService

router = APIRouter()
get_service = service_provider(RevenueDailyRepository, RevenueDailyService)


@router.get("/revenue-daily", response_model=schemas.RevenueDailyPage)
def revenue_daily(
    page: int = Query(1, ge=1, description="Trang hiện tại (1-based)"),
    page_size: int = Query(20, ge=1, le=100, description="Số dòng mỗi trang"),
    tu_ngay: str | None = Query(None, description="TỪ ngày (YYYY-MM-DD, tính cả ngày này)"),
    den_ngay: str | None = Query(None, description="ĐẾN ngày (YYYY-MM-DD, tính cả ngày này)"),
    sort: str = Query("moi_nhat", description=f"Sắp xếp: {' · '.join(SORTS)}"),
    svc: RevenueDailyService = Depends(get_service),
):
    """Doanh thu theo từng ngày — drill-down tile "Doanh thu".

    Không lọc ngày ⇒ `tong_doanh_thu` đúng bằng con số trên tile. Lọc ngày thì tổng
    đi theo khoảng đang xem (xem `schemas.RevenueDailyPage`).
    """
    return svc.revenue_daily(page, page_size, tu_ngay, den_ngay, sort)
