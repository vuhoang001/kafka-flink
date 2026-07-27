"""HTTP /radiology/orders."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import ImagingOrdersRepository
from .service import ImagingOrdersService

router = APIRouter()
get_service = service_provider(ImagingOrdersRepository, ImagingOrdersService)


@router.get("/radiology/orders", response_model=list[schemas.ImagingOrder])
def imaging_orders(
    limit: int = Query(100, ge=1, le=500, description="Số dòng tối đa"),
    svc: ImagingOrdersService = Depends(get_service),
):
    """Chỉ định CĐHA đang xử lý tại ngày báo cáo — số THẬT từ silver."""
    return svc.orders(limit)
