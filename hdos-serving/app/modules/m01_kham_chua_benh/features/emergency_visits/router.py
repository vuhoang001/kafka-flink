"""HTTP /emergency-visits."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import EmergencyVisitsRepository
from .service import EmergencyVisitsService

router = APIRouter()
get_service = service_provider(EmergencyVisitsRepository, EmergencyVisitsService)


@router.get("/emergency-visits", response_model=schemas.ExamVisitsWithWaitPage)
def emergency_visits(
    page: int = Query(1, ge=1, description="Trang hiện tại (1-based)"),
    page_size: int = Query(20, ge=1, le=100, description="Số dòng mỗi trang"),
    trang_thai: int | None = Query(
        None, ge=1, le=3,
        description="Lọc trạng thái khám: 1 Đang chờ · 2 Đang khám · 3 Đã khám. "
                    "Bỏ trống = tất cả trạng thái."),
    ngay: str | None = Query(
        None, description="Lọc theo ngày đăng ký khám (YYYY-MM-DD). Bỏ trống = hôm nay."),
    svc: EmergencyVisitsService = Depends(get_service),
):
    """Danh sách ca cấp cứu trong ngày (is_ca_cap_cuu=true), phân trang — drill-down
    card "Tổng số ca cấp cứu trong ngày"."""
    return svc.emergency_visits(page, page_size, trang_thai, ngay)
