"""HTTP /operating-rooms."""

from fastapi import APIRouter, Depends

from ...dependencies import service_provider
from . import schemas
from .repository import OrRoomsRepository
from .service import OrRoomsService

router = APIRouter()
get_service = service_provider(OrRoomsRepository, OrRoomsService)


@router.get("/operating-rooms", response_model=schemas.OperatingRooms)
def operating_rooms(svc: OrRoomsService = Depends(get_service)):
    """Trạng thái từng phòng mổ tại ngày báo cáo — số THẬT từ silver.

    Luôn trả ĐỦ số phòng trong `dim_phong_mo`, kể cả phòng hôm nay không mổ ca nào.
    """
    return svc.rooms()
