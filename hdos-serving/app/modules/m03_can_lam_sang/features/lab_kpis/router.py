"""HTTP /lab/kpis."""

from fastapi import APIRouter, Depends

from ...dependencies import service_provider
from . import schemas
from .repository import LabKpisRepository
from .service import LabKpisService

router = APIRouter()
get_service = service_provider(LabKpisRepository, LabKpisService)


# exclude_none: card không có đơn vị thì KHÔNG gửi key `unit`. FE khai
# `unit: z.string().optional()` — nhận string/undefined, KHÔNG nhận null; gửi
# `unit: null` làm vỡ Zod và sập cả trang M03.
@router.get("/lab/kpis", response_model=list[schemas.KpiCard],
            response_model_exclude_none=True)
def lab_kpis(svc: LabKpisService = Depends(get_service)):
    """3 KPI xét nghiệm — số THẬT từ silver: Mẫu đang xử lý (tách HH/SH/VS),
    TAT Huyết học TB, TAT Sinh hóa TB."""
    return svc.kpis()
