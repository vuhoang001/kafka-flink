"""HTTP /revenue/breakdown."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import RevenueBreakdownRepository
from .service import RevenueBreakdownService

router = APIRouter()
get_service = service_provider(RevenueBreakdownRepository, RevenueBreakdownService)


@router.get("/revenue/breakdown", response_model=schemas.BreakdownResponse,
            response_model_exclude_none=True)
def revenue_breakdown(
    ky: str | None = Query(None, description="ngay (mặc định) | thang — kỳ gộp"),
    svc: RevenueBreakdownService = Depends(get_service),
):
    """Cơ cấu doanh thu theo ĐỐI TƯỢNG thanh toán (BHYT · Viện phí · Dịch vụ · BH tư nhân).

    Mặc định gộp theo NGÀY BÁO CÁO để cộng ra đúng con số của card "Doanh thu hôm
    nay"; `ky=thang` chuyển sang lũy kế tháng, khớp card "Doanh thu tháng hiện tại".

    Đối tượng không phát sinh đồng nào trong kỳ VẪN được trả (doanh thu 0) — biểu
    đồ giữ đủ chú giải thay vì âm thầm mất một miếng.
    """
    return svc.breakdown(ky)
