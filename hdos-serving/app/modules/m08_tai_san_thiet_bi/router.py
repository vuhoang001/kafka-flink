from fastapi import APIRouter

from . import data

router = APIRouter(prefix="/api/v1/m08", tags=["M08 · Tài sản & Thiết bị"])


@router.get("/kpis")
def kpis():
    return data.KPIS


@router.get("/lifecycle")
def lifecycle():
    """Thiết bị theo 6 giai đoạn lifecycle."""
    return data.LIFECYCLE


@router.get("/rtls")
def rtls():
    """RFID/RTLS — vị trí thiết bị di động realtime."""
    return data.RTLS


@router.get("/maintenance")
def maintenance():
    """Lịch bảo trì phòng ngừa (PM) 30 ngày tới."""
    return data.MAINTENANCE_SCHEDULE
