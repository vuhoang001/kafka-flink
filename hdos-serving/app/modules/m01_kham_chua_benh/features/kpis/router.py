"""HTTP /kpis."""

from fastapi import APIRouter, Depends

from ...dependencies import service_provider
from . import schemas
from .repository import KpisRepository
from .service import KpisService

router = APIRouter()
get_service = service_provider(KpisRepository, KpisService)


# exclude_none: card không có đơn vị thì KHÔNG gửi key `unit` (đúng shape cũ). FE
# parse `unit: z.string().optional()` — nhận string/undefined, KHÔNG nhận null;
# gửi unit=null làm vỡ Zod → sập cả trang. Các field khác của card luôn có giá trị.
@router.get("/kpis", response_model=list[schemas.KpiCard], response_model_exclude_none=True)
def kpis(svc: KpisService = Depends(get_service)):
    """4 KPI HÔM NAY từ iceberg.hdos_silver: Tổng lượt khám · Chờ khám TB ·
    Tổng số ca cấp cứu trong ngày · Chờ tối đa."""
    return svc.kpis()
