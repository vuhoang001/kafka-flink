"""HTTP /kpis."""

from fastapi import APIRouter, Depends

from ...dependencies import service_provider
from . import schemas
from .repository import KpisRepository
from .service import KpisService

router = APIRouter()
get_service = service_provider(KpisRepository, KpisService)


# exclude_none: card không có đơn vị thì KHÔNG gửi key `unit`. FE parse
# `unit: z.string().optional()` — nhận string/undefined, KHÔNG nhận null; gửi
# unit=null làm vỡ Zod → sập cả trang M02.
@router.get("/kpis", response_model=list[schemas.KpiCard], response_model_exclude_none=True)
def kpis(svc: KpisService = Depends(get_service)):
    """4 KPI nội trú: BOR toàn viện · Giường đang dùng · Sepsis Alert NEWS2≥5 ·
    LOS trung bình (rơi về 'Dự báo xuất viện' mock khi gold chưa trả lời)."""
    return svc.kpis()
