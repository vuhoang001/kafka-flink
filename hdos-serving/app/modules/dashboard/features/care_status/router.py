"""HTTP /care-status."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import CareStatusRepository
from .service import CareStatusService

router = APIRouter()
get_service = service_provider(CareStatusRepository, CareStatusService)


@router.get("/care-status", response_model=list[schemas.CareStatusRow])
def care_status(
    ngay: str | None = Query(None, description="Ngày YYYY-MM-DD; bỏ trống = hôm nay"),
    svc: CareStatusService = Depends(get_service),
):
    """"Tổng hợp tình hình khám chữa bệnh" — số bệnh nhân đang ở mỗi trạng thái của
    luồng khám ngoại trú trong ngày (spec 15–22)."""
    return svc.care_status(ngay)
