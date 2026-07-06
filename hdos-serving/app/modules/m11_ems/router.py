from fastapi import APIRouter, Query

from app.shared import data as shared
from . import data

router = APIRouter(prefix="/api/v1/m11", tags=["M11 · Xe cấp cứu 115 (EMS)"])


@router.get("/kpis")
def kpis():
    return data.KPIS


@router.get("/vehicles")
def vehicles(status: str | None = Query(None, description="available / dispatched / onscene / transporting / returning")):
    """Trạng thái đội xe (GPS realtime)."""
    rows = shared.EMS_VEHICLES
    if status:
        rows = [v for v in rows if v["status"] == status.lower()]
    return rows


@router.get("/active-cases")
def active_cases():
    """Ca active realtime (P1)."""
    return data.ACTIVE_CASES


@router.get("/stroke-timeline")
def stroke_timeline():
    """Case study: quy trình 12 bước Stroke của xe ALS-07."""
    return data.STROKE_TIMELINE


@router.get("/monthly-kpis")
def monthly_kpis():
    """Bảng KPI EMS tháng so chuẩn quốc tế."""
    return data.MONTHLY_KPIS
