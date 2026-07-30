"""HTTP /revenue-breakdown."""

from fastapi import APIRouter, Depends

from ...dependencies import service_provider
from . import schemas
from .repository import RevenueBreakdownRepository
from .service import RevenueBreakdownService

router = APIRouter()
get_service = service_provider(RevenueBreakdownRepository, RevenueBreakdownService)


@router.get("/revenue-breakdown", response_model=schemas.RevenueBreakdown)
def revenue_breakdown(svc: RevenueBreakdownService = Depends(get_service)):
    """Biểu đồ "Phân loại doanh thu" — doanh thu và tỷ lệ theo từng đối tượng thanh
    toán (BHYT · Viện phí · Dịch vụ · BH tư nhân) (spec 23–25)."""
    return svc.revenue_breakdown()
