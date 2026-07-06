from fastapi import APIRouter

from . import data

router = APIRouter(prefix="/api/v1/m13", tags=["M13 · Ecosystem Integration"])


@router.get("/government-connections")
def government_connections():
    """Kết nối cơ quan nhà nước (BYT, BHXH, CDC...)."""
    return data.GOVERNMENT_CONNECTIONS


@router.get("/private-partners")
def private_partners():
    """Đối tác tư nhân (bảo hiểm, telemedicine, pharmacy)."""
    return data.PRIVATE_PARTNERS


@router.get("/wearables")
def wearables():
    """Wearable & home monitoring."""
    return data.WEARABLES


@router.get("/api-traffic")
def api_traffic():
    """API Gateway — traffic 24h."""
    return data.API_TRAFFIC
