"""HTTP /max-waiting-by-day."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import MaxWaitingByDayRepository
from .service import MaxWaitingByDayService

router = APIRouter()
get_service = service_provider(MaxWaitingByDayRepository, MaxWaitingByDayService)


@router.get("/max-waiting-by-day", response_model=schemas.MaxWaitingByDayPage)
def max_waiting_by_day(
    page: int = Query(1, ge=1, description="Trang hiện tại (1-based)"),
    page_size: int = Query(20, ge=1, le=100, description="Số dòng mỗi trang"),
    from_date: str | None = Query(None, alias="from", description="Từ ngày (YYYY-MM-DD)"),
    to_date: str | None = Query(None, alias="to", description="Đến ngày (YYYY-MM-DD)"),
    svc: MaxWaitingByDayService = Depends(get_service),
):
    """Mỗi ngày lấy lượt chờ dài nhất (trang_thai=1). Mặc định 7 ngày gần nhất."""
    return svc.max_waiting_by_day(page, page_size, from_date, to_date)
