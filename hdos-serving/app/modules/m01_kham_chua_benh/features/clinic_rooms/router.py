"""HTTP /clinic-rooms."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import ClinicRoomsRepository
from .service import ClinicRoomsService

router = APIRouter()
get_service = service_provider(ClinicRoomsRepository, ClinicRoomsService)


@router.get("/clinic-rooms", response_model=list[schemas.ClinicRoom])
def clinic_rooms(
    ngay: str | None = Query(None, description="Ngày đăng ký khám YYYY-MM-DD; bỏ trống = toàn bộ"),
    svc: ClinicRoomsService = Depends(get_service),
):
    """Tải theo phòng khám — gom theo phòng ban từ polaris_silver.hdos_dm."""
    return svc.clinic_rooms(ngay)
