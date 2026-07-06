from fastapi import APIRouter

from . import data

router = APIRouter(prefix="/api/v1/m06", tags=["M06 · Tài chính (RCM + DRG)"])


@router.get("/kpis")
def kpis():
    return data.KPIS


@router.get("/revenue/hourly")
def revenue_hourly():
    """Doanh thu theo giờ hôm nay."""
    return {"hourly": data.REVENUE_HOURLY, "plan_billion": 4.2, "forecast_eod_billion": 2.97}


@router.get("/revenue/breakdown")
def revenue_breakdown():
    """Phân loại doanh thu theo nguồn."""
    return data.REVENUE_BREAKDOWN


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
    """Profitability theo khoa."""
    return data.PROFITABILITY
