"""HTTP /status-breakdown."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import StatusBreakdownRepository
from .service import StatusBreakdownService

router = APIRouter()
get_service = service_provider(StatusBreakdownRepository, StatusBreakdownService)


@router.get("/status-breakdown", response_model=list[schemas.StatusBreakdownRow])
def status_breakdown(
    ngay: str | None = Query(
        None, description="Ngày đăng ký khám (YYYY-MM-DD). Bỏ trống = HÔM NAY."),
    svc: StatusBreakdownService = Depends(get_service),
):
    """Số lượt khám theo trạng thái của một ngày, gộp 3 chiều vào một danh sách
    phẳng cho bar chart: trạng thái khám · trạng thái xét nghiệm · cột mốc
    (nhập viện, đã thanh toán). Trạng thái không có lượt nào vẫn trả total=0."""
    return svc.status_breakdown(ngay)
