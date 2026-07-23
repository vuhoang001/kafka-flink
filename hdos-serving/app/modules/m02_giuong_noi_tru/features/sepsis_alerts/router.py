"""HTTP /sepsis-alerts."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from ...common.status import NEWS2_WARNING
from . import schemas
from .repository import SepsisAlertsRepository
from .service import SepsisAlertsService

router = APIRouter()
get_service = service_provider(SepsisAlertsRepository, SepsisAlertsService)


@router.get("/sepsis-alerts", response_model=schemas.SepsisAlertsPage)
def sepsis_alerts(
    page: int = Query(1, ge=1, description="Trang hiện tại (1-based)"),
    page_size: int = Query(20, ge=1, le=100, description="Số dòng mỗi trang"),
    min_news2: int = Query(
        NEWS2_WARNING, ge=0, le=20,
        description=f"Chỉ BN có NEWS2 ≥ N. Mặc định {NEWS2_WARNING} — đúng ngưỡng card KPI."),
    khoa: str | None = Query(None, description="Lọc theo tên khoa (khớp một phần)"),
    q: str | None = Query(None, description="Tìm theo tên hoặc mã bệnh nhân"),
    svc: SepsisAlertsService = Depends(get_service),
):
    """Danh sách BN cảnh báo sepsis — drill-down card "Sepsis Alert NEWS2≥5".

    ⚠️ DỮ LIỆU MOCK: HIS không chấm NEWS2 (không có luồng sinh hiệu). Trường
    `nguon` trong response = "mock" để FE gắn nhãn.
    """
    return svc.sepsis_alerts(page, page_size, min_news2, khoa, q)
