from fastapi import APIRouter

from . import data

router = APIRouter(prefix="/api/v1/m04", tags=["M04 · Phẫu thuật & Gây mê"])


@router.get("/kpis")
def kpis():
    return data.KPIS


@router.get("/operating-rooms")
def operating_rooms():
    """Trạng thái 8 phòng mổ realtime."""
    return data.OPERATING_ROOMS


@router.get("/active-surgery")
def active_surgery():
    """Timeline ca mổ đang diễn ra (OR-05 · CABG)."""
    return data.ACTIVE_SURGERY_TIMELINE


@router.get("/supplies")
def supplies():
    """Vật tư phòng mổ — kiểm kê tự động."""
    return data.OR_SUPPLIES
