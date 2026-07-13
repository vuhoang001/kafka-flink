from fastapi import APIRouter, Query

from . import data
from app.shared import gold
from app.shared.trino_client import dmy, query_or

router = APIRouter(prefix="/api/v1/m01", tags=["M01 · Khám chữa bệnh"])


@router.get("/kpis")
def kpis():
    """Lượt khám = số thật (kèm % so ngày trước). Thời gian chờ & triage GIỮ MOCK —
    gold không có mốc thời gian hàng đợi (giờ đăng ký / giờ được gọi) nên không
    tính được, bịa ra thì tệ hơn là để mock."""
    cards = [dict(c) for c in data.KPIS]
    flow = query_or(
        "SELECT date_key, so_luot_kham, so_benh_nhan FROM mart_patient_flow_daily "
        "ORDER BY date_key DESC LIMIT 2", None)
    if flow:
        r = flow[0]
        trend = f"{r['so_benh_nhan']} BN · ngày {dmy(r['date_key'])}"
        if len(flow) > 1 and flow[1]["so_luot_kham"]:
            pct = (r["so_luot_kham"] - flow[1]["so_luot_kham"]) / flow[1]["so_luot_kham"] * 100
            trend = f"{'▲' if pct >= 0 else '▼'} {abs(pct):.0f}% · {trend}"
        cards[0] = {**cards[0], "value": r["so_luot_kham"], "trend": trend}
    return cards


@router.get("/visits-by-department")
def visits_by_department(
    dept: str | None = Query(None, description="Lọc theo tên khoa (khớp một phần, không phân biệt hoa thường)"),
    limit: int = Query(50, ge=1, le=500),
):
    """Lượt chỉ định + doanh thu theo khoa — gold mart thật."""
    where = ""
    if dept:
        where = f"WHERE lower(departmentname) LIKE lower('%{gold.safe_str(dept)}%') "
    return query_or(
        f"SELECT departmentname, so_chi_dinh, doanh_thu, phan_bhyt "
        f"FROM mart_revenue_by_department {where}"
        f"ORDER BY so_chi_dinh DESC LIMIT {gold.safe_limit(limit, 50)}", [])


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


@router.get("/flow-daily")
def flow_daily(
    from_date: str | None = Query(None, alias="from", description="Từ ngày (YYYY-MM-DD)"),
    to_date: str | None = Query(None, alias="to", description="Đến ngày (YYYY-MM-DD)"),
    limit: int = Query(30, ge=1, le=500),
    order: str = Query("desc", pattern="^(asc|desc)$", description="Thứ tự theo ngày"),
):
    """Lượt khám + số bệnh nhân duy nhất theo ngày — gold mart thật.

    Vẽ line chart thì dùng order=asc. Dữ liệu có 149 ngày (đến ~11/06/2026).
    """
    conds = []
    if f := gold.safe_date(from_date, "from"):
        conds.append(f"date_key >= DATE '{f}'")
    if t := gold.safe_date(to_date, "to"):
        conds.append(f"date_key <= DATE '{t}'")
    where = f"WHERE {' AND '.join(conds)} " if conds else ""
    return query_or(
        f"SELECT date_key, year, month, so_luot_kham, so_benh_nhan "
        f"FROM mart_patient_flow_daily {where}"
        f"ORDER BY date_key {order.upper()} LIMIT {gold.safe_limit(limit)}", [])
