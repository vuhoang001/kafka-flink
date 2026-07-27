"""HTTP /stats-by-department."""

from fastapi import APIRouter, Depends

from ...dependencies import service_provider
from . import schemas
from .repository import DeptStatsRepository
from .service import DeptStatsService

router = APIRouter()
get_service = service_provider(DeptStatsRepository, DeptStatsService)


@router.get("/stats-by-department", response_model=list[schemas.DeptStat])
def stats_by_department(svc: DeptStatsService = Depends(get_service)):
    """Số ca mổ, thời lượng TB, tai biến, tử vong theo khoa — gold mart của partner
    (toàn kỳ dữ liệu, KHÔNG lọc theo ngày báo cáo)."""
    return svc.stats()
