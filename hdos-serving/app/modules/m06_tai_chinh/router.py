from fastapi import APIRouter

from app.shared.trino_client import query_or
from . import data

router = APIRouter(prefix="/api/v1/m06", tags=["M06 · Tài chính (RCM + DRG)"])


def _with_pct(rows):
    """Thêm cột pct = tỉ trọng doanh thu (cho biểu đồ cơ cấu)."""
    total = sum(r["revenue"] for r in rows) or 1
    for r in rows:
        r["pct"] = round(r["revenue"] / total * 100, 1)
    return rows


@router.get("/kpis")
def kpis():
    return data.KPIS


@router.get("/revenue/hourly")
def revenue_hourly():
    """Doanh thu theo giờ hôm nay."""
    return {"hourly": data.REVENUE_HOURLY, "plan_billion": 4.2, "forecast_eod_billion": 2.97}


@router.get("/revenue/breakdown")
def revenue_breakdown():
    """Cơ cấu doanh thu theo đối tượng (BHYT/viện phí/dịch vụ) — gold mart thật."""
    rows = query_or(
        "SELECT ten_doi_tuong AS source, doanh_thu AS revenue, so_chi_dinh "
        "FROM mart_revenue_by_service_object ORDER BY revenue DESC",
        None,
    )
    return _with_pct(rows) if rows else data.REVENUE_BREAKDOWN


@router.get("/revenue/daily")
def revenue_daily():
    """Doanh thu theo ngày (BHYT vs bệnh nhân tự trả) — gold mart thật."""
    return query_or(
        "SELECT date_key, year, month, so_chi_dinh, doanh_thu, phan_bhyt, phan_benh_nhan "
        "FROM mart_revenue_daily ORDER BY date_key DESC LIMIT 30",
        [],
    )


@router.get("/billing-alerts")
def billing_alerts():
    """Cảnh báo sai lệch chỉ định/thanh toán (RPA quét 100% hồ sơ)."""
    return data.BILLING_ALERTS


@router.get("/rcm")
def rcm():
    """Revenue Cycle Management — 10 bước + KPI."""
    return {"steps": data.RCM_STEPS, "kpis": data.RCM_KPIS}


@router.get("/insurance-claims")
def insurance_claims():
    """Hồ sơ BHYT đang xử lý."""
    return data.INSURANCE_CLAIMS


@router.get("/drg")
def drg():
    """DRG costing: KPI + top DRG theo khối lượng & margin."""
    return {"kpis": data.DRG_KPIS, "top": data.DRG_TOP}


@router.get("/profitability")
def profitability():
    """Doanh thu theo khoa (BHYT + tổng) — gold mart thật."""
    return query_or(
        "SELECT departmentname AS dept, doanh_thu AS revenue, phan_bhyt, so_chi_dinh "
        "FROM mart_revenue_by_department ORDER BY revenue DESC",
        data.PROFITABILITY,
    )
