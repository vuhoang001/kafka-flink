"""HTTP /kpis."""

from fastapi import APIRouter, Depends

from ...dependencies import service_provider
from . import schemas
from .repository import KpisRepository
from .service import KpisService

router = APIRouter()
get_service = service_provider(KpisRepository, KpisService)


@router.get("/kpis", response_model=list[schemas.KpiCard])
def kpis(svc: KpisService = Depends(get_service)):
    """4 KPI HÔM NAY từ iceberg.hdos_silver: Tổng lượt khám · Chờ khám TB ·
    Tổng số ca cấp cứu trong ngày · Chờ tối đa."""
    return svc.kpis()
