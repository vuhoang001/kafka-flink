from fastapi import APIRouter
from pydantic import BaseModel

from . import data

router = APIRouter(prefix="/api/v1/m20", tags=["M20 · Research Platform"])


class CohortQuery(BaseModel):
    criteria: str
    date_from: str = "2024-01-01"
    date_to: str = "2026-04-20"
    min_n: int = 300


@router.get("/kpis")
def kpis():
    return data.KPIS


@router.get("/trials")
def trials():
    """Clinical Trials đang chạy."""
    return data.TRIALS


@router.post("/cohort")
def build_cohort(query: CohortQuery):
    """Cohort Builder mô phỏng — luôn trả kết quả demo 487 BN."""
    return {
        "criteria": query.criteria,
        "period": f"{query.date_from} → {query.date_to}",
        "matched": 487,
        "min_n": query.min_n,
        "sufficient": 487 >= query.min_n,
        "note": "Auto de-identified theo HIPAA Safe Harbor · Sẵn sàng export · Audit trail logged",
    }


@router.get("/revenue")
def revenue():
    """Data Monetization Revenue (YTD)."""
    return {"streams": data.REVENUE, **data.REVENUE_SUMMARY}
