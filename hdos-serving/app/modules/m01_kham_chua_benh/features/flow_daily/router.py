"""HTTP /flow-daily."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import FlowDailyRepository
from .service import FlowDailyService

router = APIRouter()
get_service = service_provider(FlowDailyRepository, FlowDailyService)


@router.get("/flow-daily", response_model=list[schemas.FlowDaily])
def flow_daily(
    from_date: str | None = Query(None, alias="from", description="Từ ngày (YYYY-MM-DD)"),
    to_date: str | None = Query(None, alias="to", description="Đến ngày (YYYY-MM-DD)"),
    limit: int = Query(30, ge=1, le=500),
    order: str = Query("desc", pattern="^(asc|desc)$", description="Thứ tự theo ngày"),
    svc: FlowDailyService = Depends(get_service),
):
    """Lượt khám theo ngày (mart), tách theo trạng thái để vẽ stacked chart."""
    return svc.flow_daily(from_date, to_date, limit, order)
