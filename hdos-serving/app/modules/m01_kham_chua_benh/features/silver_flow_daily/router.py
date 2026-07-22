"""HTTP /silver/flow-daily."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import SilverFlowDailyRepository
from .service import SilverFlowDailyService

router = APIRouter()
get_service = service_provider(SilverFlowDailyRepository, SilverFlowDailyService)


@router.get("/silver/flow-daily", response_model=list[schemas.FlowDaily])
def silver_flow_daily(
    limit: int = Query(30, ge=1, le=500),
    order: str = Query("desc", pattern="^(asc|desc)$", description="Thứ tự theo ngày"),
    svc: SilverFlowDailyService = Depends(get_service),
):
    """Lượt khám theo ngày (tách theo trạng thái khám) — thẳng từ fact silver."""
    return svc.silver_flow_daily(limit, order)
