from fastapi import APIRouter, HTTPException, Query

from . import data

router = APIRouter(prefix="/api/v1/m16", tags=["M16 · Runbook & Incident"])


@router.get("/kpis")
def kpis():
    return data.KPIS


@router.get("/incidents")
def incidents(
    level: str | None = Query(None, description="L1 / L2 / L3"),
    module: str | None = Query(None, description="Lọc theo module, vd M07"),
):
    """Danh sách sự cố đang active (kèm runbook steps + RACI)."""
    rows = data.INCIDENTS
    if level:
        rows = [i for i in rows if i["level"] == level.upper()]
    if module:
        rows = [i for i in rows if i["module"] == module.upper()]
    return rows


@router.get("/incidents/{incident_id}")
def incident_detail(incident_id: str):
    for i in data.INCIDENTS:
        if i["id"].lower() == incident_id.lower():
            return i
    raise HTTPException(404, f"Không tìm thấy sự cố {incident_id}")
