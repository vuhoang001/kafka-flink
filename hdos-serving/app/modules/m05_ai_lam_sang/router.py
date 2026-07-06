from fastapi import APIRouter

from app.shared import data as shared
from . import data

router = APIRouter(prefix="/api/v1/m05", tags=["M05 · AI Lâm sàng (CDSS)"])


@router.get("/kpis")
def kpis():
    return data.KPIS


@router.get("/cdss-alerts")
def cdss_alerts():
    """Cảnh báo CDSS tại điểm kê đơn (5 lớp kiểm tra)."""
    return data.CDSS_ALERTS


@router.get("/news2")
def news2_monitoring():
    """Sepsis Alert Monitoring — BN có NEWS2 ≥ 3, cập nhật mỗi 15 phút."""
    watched = [p for p in shared.INPATIENTS if p["news2"] >= 3]
    return [
        {**p, "alert_level": "L3" if p["news2"] >= 7 else "L2" if p["news2"] >= 5 else "watch"}
        for p in watched
    ]


@router.get("/sepsis-bundle")
def sepsis_bundle():
    """Sepsis Bundle 1h compliance tháng này."""
    return {"items": data.SEPSIS_BUNDLE, **data.SEPSIS_BUNDLE_OVERALL}


@router.get("/voice-emr")
def voice_emr():
    """Thống kê Voice-to-Text EMR."""
    return data.VOICE_EMR
