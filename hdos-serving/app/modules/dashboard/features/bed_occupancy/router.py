"""HTTP /bed-occupancy."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import BedOccupancyRepository
from .service import BedOccupancyService

router = APIRouter()
get_service = service_provider(BedOccupancyRepository, BedOccupancyService)


@router.get("/bed-occupancy", response_model=list[schemas.BedOccupancyRow])
def bed_occupancy(
    dept: str | None = Query(None, description="Lọc theo tên khoa (khớp một phần)"),
    type: str | None = Query(None, description="Nhóm khoa: critical / ob / peds / cardio / onco / surg / med"),
    min_bor: int | None = Query(None, ge=0, le=100, description="Chỉ khoa có BOR >= N%"),
    svc: BedOccupancyService = Depends(get_service),
):
    """Biểu đồ "Công suất giường theo khoa" — giường kế hoạch, giường đang dùng và
    tỷ lệ sử dụng của từng khoa nội trú (spec 10–13)."""
    return svc.bed_occupancy(dept, type, min_bor)
