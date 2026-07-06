from fastapi import APIRouter

from . import data

router = APIRouter(prefix="/api/v1/m12", tags=["M12 · Patient Journey"])


@router.get("/kpis")
def kpis():
    return data.KPIS


@router.get("/journey-stages")
def journey_stages():
    """Hành trình bệnh nhân 7 giai đoạn."""
    return data.JOURNEY_STAGES


@router.get("/channels")
def channels():
    """Kênh tương tác Omni-channel."""
    return data.CHANNELS


@router.get("/nps-touchpoints")
def nps_touchpoints():
    """NPS theo điểm chạm."""
    return data.NPS_TOUCHPOINTS


@router.get("/customer-360")
def customer_360():
    """Customer 360 — BN điển hình."""
    return data.CUSTOMER_360
