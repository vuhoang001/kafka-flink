from fastapi import APIRouter

from . import data

router = APIRouter(prefix="/api/v1/m17", tags=["M17 · Digital Twin"])


@router.get("/kpis")
def kpis():
    return data.KPIS


@router.get("/floor-plan")
def floor_plan():
    """Floor plan 3D tầng 4 (ICU + HSTC) — live sync."""
    return data.FLOOR_PLAN


@router.get("/scenarios")
def scenarios():
    """What-if scenarios — mô phỏng quyết định BGĐ."""
    return {"scenarios": data.SCENARIOS, **data.SUMMARY}
