from fastapi import APIRouter, Query

from app.shared import data as shared
from . import data

router = APIRouter(prefix="/api/v1/m07", tags=["M07 · Chuỗi cung ứng"])


@router.get("/kpis")
def kpis():
    return data.KPIS


@router.get("/inventory")
def inventory(status: str | None = Query(None, description="OUT / LOW / OK")):
    """Danh sách tồn kho thuốc (ABC-VED, FEFO)."""
    drugs = shared.DRUGS
    if status:
        drugs = [d for d in drugs if d["status"] == status.upper()]
    return drugs


@router.get("/purchase-orders")
def purchase_orders():
    """Đơn hàng (PO) đang xử lý."""
    return data.PURCHASE_ORDERS


@router.get("/vendors")
def vendors():
    """Vendor Scorecard — top nhà cung cấp."""
    return data.VENDORS


@router.get("/cold-chain")
def cold_chain():
    """Cold Chain IoT — sensor nhiệt độ."""
    return data.COLD_CHAIN


@router.get("/tenders")
def tenders():
    """Gói thầu đang mở."""
    return data.TENDERS
