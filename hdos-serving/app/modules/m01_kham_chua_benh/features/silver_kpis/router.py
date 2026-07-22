"""HTTP /silver/kpis."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import SilverKpisRepository
from .service import SilverKpisService

router = APIRouter()
get_service = service_provider(SilverKpisRepository, SilverKpisService)


# exclude_none: bỏ key `unit` khi null để khớp shape cũ (FE unit optional-string,
# không nhận null). Xem chú thích ở features/kpis/router.py.
@router.get("/silver/kpis", response_model=list[schemas.KpiCard], response_model_exclude_none=True)
def silver_kpis(
    ngay: str | None = Query(None, description="Ngày YYYY-MM-DD; bỏ trống = ngày mới nhất"),
    svc: SilverKpisService = Depends(get_service),
):
    """4 KPI của ngày mới nhất, tính thẳng từ iceberg.hdos_silver.fact_kham_chua_benh."""
    return svc.silver_kpis(ngay)
