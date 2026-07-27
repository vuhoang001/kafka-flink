"""HTTP /radiology/kpis."""

from fastapi import APIRouter, Depends

from ...dependencies import service_provider
from . import schemas
from .repository import RadiologyKpisRepository
from .service import RadiologyKpisService

router = APIRouter()
get_service = service_provider(RadiologyKpisRepository, RadiologyKpisService)


# exclude_none — cùng lý do với /lab/kpis: giữ nguyên JSON của router phẳng cũ,
# không đẻ ra key `unit: null` làm vỡ Zod phía FE.
@router.get("/radiology/kpis", response_model=list[schemas.KpiCard],
            response_model_exclude_none=True)
def radiology_kpis(svc: RadiologyKpisService = Depends(get_service)):
    """4 KPI chẩn đoán hình ảnh — card số ca & TG trả kết quả lấy số thật ngày mới
    nhất; Hàng chờ CT và PACS Storage vẫn là mock."""
    return svc.kpis()
