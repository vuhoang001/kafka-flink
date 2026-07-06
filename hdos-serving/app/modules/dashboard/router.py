from fastapi import APIRouter

from app.shared import data as shared
from app.shared.trino_client import query_or
from . import data

router = APIRouter(prefix="/api/v1/dashboard", tags=["Executive Dashboard"])


@router.get("/kpis")
def kpis():
    """6 KPI chính trên Executive Dashboard."""
    return data.KPIS


@router.get("/bed-occupancy")
def bed_occupancy():
    """Công suất giường theo khoa (BOR realtime)."""
    return [
        {**d, "bor_pct": round(d["occupied"] / d["beds"] * 100)}
        for d in shared.DEPTS
    ]


@router.get("/alerts")
def alerts():
    """Cảnh báo đang kích hoạt (top 4 trên dashboard)."""
    return shared.ALERTS[:4]


@router.get("/patient-flow")
def patient_flow():
    """Dòng bệnh nhân hôm nay."""
    return {"stages": data.PATIENT_FLOW, "avg_tat_minutes": 23, "refresh": "5 phút"}


@router.get("/revenue")
def revenue():
    """Cơ cấu doanh thu (gold mart thật) + forecast EOD (mock)."""
    rows = query_or(
        "SELECT ten_doi_tuong AS source, doanh_thu AS revenue "
        "FROM mart_revenue_by_service_object ORDER BY revenue DESC",
        None,
    )
    if rows:
        total = sum(r["revenue"] for r in rows) or 1
        for r in rows:
            r["pct"] = round(r["revenue"] / total * 100, 1)
    breakdown = rows if rows else data.REVENUE_BREAKDOWN
    return {"breakdown": breakdown, **data.REVENUE_SUMMARY}


@router.get("/ems")
def ems():
    """Tóm tắt xe cấp cứu 115 (top 4)."""
    return shared.EMS_VEHICLES[:4]


@router.get("/pathways")
def pathways():
    """Clinical Pathway compliance (top 4)."""
    return shared.PATHWAYS[:4]


@router.get("/population-health")
def population_health():
    """Population Health registry (top 5)."""
    return shared.REGISTRIES[:5]
