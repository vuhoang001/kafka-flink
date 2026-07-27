"""HTTP /kpis."""

from fastapi import APIRouter, Depends

from ...dependencies import service_provider
from . import schemas
from .repository import OrKpisRepository
from .service import OrKpisService

router = APIRouter()
get_service = service_provider(OrKpisRepository, OrKpisService)


# exclude_none: card không có đơn vị thì KHÔNG gửi key `unit`. FE khai
# `unit: z.string().optional()` — nhận string/undefined, KHÔNG nhận null; gửi
# `unit: null` làm vỡ Zod và sập cả trang M04. (Đã vấp đúng lỗi này ở m03.)
@router.get("/kpis", response_model=list[schemas.KpiCard],
            response_model_exclude_none=True)
def kpis(svc: OrKpisService = Depends(get_service)):
    """4 KPI phòng mổ — số THẬT từ silver: Số phòng mổ, Ca mổ hôm nay,
    Tai biến, Tử vong."""
    return svc.kpis()
