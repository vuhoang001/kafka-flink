from fastapi import APIRouter, Query

from . import data

router = APIRouter(prefix="/api/v1/m01", tags=["M01 · Khám chữa bệnh"])


@router.get("/kpis")
def kpis():
    return data.KPIS


@router.get("/clinic-rooms")
def clinic_rooms():
    """Tải theo phòng khám (thời gian chờ + số BN)."""
    return data.CLINIC_ROOMS


@router.get("/forecast")
def forecast():
    """Dự báo AI lượt khám 4 giờ tới."""
    return {"hourly": data.FORECAST, "peak_hour": "13:00"}


@router.get("/patient-flow")
def patient_flow():
    """Dòng chảy bệnh nhân hôm nay (7 bước)."""
    return {"stages": data.PATIENT_FLOW, "avg_tat_minutes": 23}


@router.get("/emergency-cases")
def emergency_cases(triage: str | None = Query(None, description="Lọc theo mức triage: P1/P2/P3")):
    """Danh sách ca cấp cứu đang xử lý."""
    cases = data.EMERGENCY_CASES
    if triage:
        cases = [c for c in cases if c["triage"] == triage.upper()]
    return cases
