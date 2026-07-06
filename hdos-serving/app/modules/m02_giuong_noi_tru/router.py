from fastapi import APIRouter, HTTPException, Query

from app.shared import data as shared
from . import data
from app.shared.trino_client import query_or

router = APIRouter(prefix="/api/v1/m02", tags=["M02 · Giường & Nội trú"])


@router.get("/kpis")
def kpis():
    return data.KPIS


@router.get("/departments")
def departments(name: str | None = Query(None, description="Lọc theo tên khoa")):
    """Heatmap giường theo khoa: mỗi khoa kèm trạng thái từng giường."""
    depts = shared.DEPTS
    if name:
        depts = [d for d in depts if d["name"] == name]
    result = []
    for d in depts:
        beds = []
        for i in range(d["beds"]):
            if i < d["occupied"]:
                state = "occupied"
            elif i == d["occupied"]:
                state = "cleaning"
            else:
                state = "free"
            beds.append({"bed_no": i + 1, "state": state})
        result.append({
            **d,
            "bor_pct": round(d["occupied"] / d["beds"] * 100),
            "bed_map": beds,
        })
    return result


@router.get("/inpatients")
def inpatients(
    dept: str | None = Query(None, description="Lọc theo khoa"),
    status: str | None = Query(None, description="CRITICAL / SEPSIS / OK / DISCHARGE"),
):
    """Danh sách BN nội trú — Critical & Sepsis."""
    patients = shared.INPATIENTS
    if dept:
        patients = [p for p in patients if p["dept"] == dept]
    if status:
        patients = [p for p in patients if p["status"] == status.upper()]
    return patients


@router.get("/inpatients/{mrn}")
def inpatient_detail(mrn: str):
    for p in shared.INPATIENTS:
        if p["mrn"] == mrn:
            return p
    raise HTTPException(404, f"Không tìm thấy BN {mrn}")


@router.get("/los-by-department")
def los_by_department():
    """Số ngày nằm viện trung bình (LOS) theo khoa — gold mart thật."""
    return query_or(
        "SELECT departmentname, so_dot_dieu_tri, los_trung_binh "
        "FROM mart_inpatient_los", [])
