"""HTTP /ai/kpis — thuần mock nên không qua repository/nguồn dữ liệu."""

from fastapi import APIRouter, Depends

from . import schemas
from .service import AiKpisService

router = APIRouter()


def get_service() -> AiKpisService:
    return AiKpisService()


# exclude_none — card "Phim AI flag hôm nay" không có đơn vị, đừng gửi `unit: null`
# (cùng lý do với /lab/kpis).
@router.get("/ai/kpis", response_model=list[schemas.KpiCard],
            response_model_exclude_none=True)
def ai_kpis(svc: AiKpisService = Depends(get_service)):
    """3 KPI mô hình AI đọc phim — CÒN LÀ MOCK."""
    return svc.kpis()
