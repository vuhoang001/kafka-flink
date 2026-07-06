from fastapi import APIRouter, Query

from app.shared import data as shared
from . import data
from app.shared.trino_client import query_or

router = APIRouter(prefix="/api/v1/m09", tags=["M09 · Nhân sự & Credentialing"])


def _salary(staff: dict) -> dict:
    """Tính bảng lương mô phỏng theo đúng công thức trên UI."""
    title = staff["title"]
    if "CKII" in title:
        base = 18
    elif "CKI" in title or "Bác sĩ" in title:
        base = 15
    elif "Điều dưỡng" in title or "KTV" in title:
        base = 10
    else:
        base = 9
    shift = 4.2 if "Bác sĩ" in title else 2.8
    hazard = 1.2
    bonus = round(base * staff["kpi"] / 100 * 0.15, 1)
    return {
        "name": staff["name"],
        "base_million": base,
        "shift_allowance_million": shift,
        "hazard_allowance_million": hazard,
        "kpi_bonus_million": bonus,
        "total_million": round(base + shift + hazard + bonus, 1),
    }


@router.get("/kpis")
def kpis():
    """Card tổng nhân sự = số thật từ dim_staff; ca trực/CCHN chưa có nguồn → mock.
    (isdanglamviec trong HIS test = 0 toàn bộ nên không dùng để đếm 'đang làm việc')."""
    cards = [dict(c) for c in data.KPIS]
    rows = query_or("SELECT count(*) AS n FROM dim_staff", None)
    if rows:
        cards[0] = {**cards[0], "value": rows[0]["n"], "trend": "hồ sơ nhân viên trong HIS"}
    return cards


@router.get("/staff")
def staff(dept: str | None = Query(None), status: str | None = Query(None, description="ON / OFF / LEAVE")):
    """Danh sách nhân viên (KPI, CME, CCHN, trạng thái trực)."""
    rows = shared.STAFF
    if dept:
        rows = [s for s in rows if s["dept"] == dept]
    if status:
        rows = [s for s in rows if s["status"] == status.upper()]
    return rows


@router.get("/shifts")
def shifts():
    """Lịch trực tuần này — AI generated (Sáng/Chiều/Đêm vs nhu cầu)."""
    return [
        {**s, "total": s["morning"] + s["afternoon"] + s["night"],
         "sufficient": s["morning"] + s["afternoon"] + s["night"] >= s["required"]}
        for s in data.SHIFTS
    ]


@router.get("/alerts")
def hr_alerts():
    """Cảnh báo nhân sự."""
    return data.HR_ALERTS


@router.get("/credentials/expiring")
def expiring_credentials():
    """Chứng chỉ sắp hết hạn 90 ngày tới."""
    return data.EXPIRING_CREDENTIALS


@router.get("/cme")
def cme_progress():
    """CME Progress theo TT 22/2013/TT-BYT (60 giờ/5 năm)."""
    return [
        {"name": s["name"], "cme_hours": s["cme_hours"], "required_hours": 60,
         "pct": round(s["cme_hours"] / 60 * 100)}
        for s in shared.STAFF
    ]


@router.get("/payroll")
def payroll():
    """Bảng lương mô phỏng (lương CB + PC trực + PC độc hại + thưởng KPI)."""
    return {"kpis": data.PAYROLL_KPIS, "rows": [_salary(s) for s in shared.STAFF]}


@router.get("/workload")
def workload():
    """Khối lượng công việc theo nhân viên — gold mart thật."""
    return query_or(
        "SELECT ho_ten, chuc_vu, so_hoat_dong, tong_phut "
        "FROM mart_staff_workload", [])
