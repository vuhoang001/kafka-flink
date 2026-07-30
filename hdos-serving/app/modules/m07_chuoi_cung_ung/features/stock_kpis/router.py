"""HTTP /kpis."""

from fastapi import APIRouter, Depends

from ...dependencies import service_provider
from . import schemas
from .repository import StockKpisRepository
from .service import StockKpisService

router = APIRouter()
get_service = service_provider(StockKpisRepository, StockKpisService)


# exclude_none: card không có đơn vị thì KHÔNG gửi key `unit`. FE khai
# `unit: z.string().optional()` — nhận string/undefined, KHÔNG nhận null; gửi
# `unit: null` làm vỡ Zod và sập cả trang M07. (Đã vấp đúng lỗi này ở m03.)
@router.get("/kpis", response_model=list[schemas.KpiCard],
            response_model_exclude_none=True)
def kpis(svc: StockKpisService = Depends(get_service)):
    """4 KPI kho thuốc/VTYT — số THẬT từ silver: Tổng mã thuốc, Hết kho A-V,
    Sắp hết (<Min), Sắp hết hạn 30 ngày."""
    return svc.kpis()
