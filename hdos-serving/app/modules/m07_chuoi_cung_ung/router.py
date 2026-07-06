from fastapi import APIRouter, Query

from app.shared import data as shared
from . import data
from app.shared.trino_client import query_or

router = APIRouter(prefix="/api/v1/m07", tags=["M07 · Chuỗi cung ứng"])


@router.get("/kpis")
def kpis():
    """3 card kho thuốc = số thật từ dim_medicine + fact_inventory_snapshot; FEFO giữ mock."""
    cards = [dict(c) for c in data.KPIS]
    tot = query_or("SELECT count(*) AS n FROM dim_medicine", None)
    if tot:
        cards[0] = {**cards[0], "value": tot[0]["n"], "trend": "mã trong danh mục thuốc"}
    stock = query_or(
        "SELECT count_if(ton <= 0) AS het, count_if(ton > 0 AND ton < 10) AS sap "
        "FROM (SELECT medicineid, sum(soluongtonkho) AS ton "
        "      FROM fact_inventory_snapshot GROUP BY medicineid) t", None)
    if stock:
        cards[1] = {**cards[1], "label": "Hết kho", "value": stock[0]["het"],
                    "trend": "tồn ≤ 0 trên mọi kho"}
        cards[2] = {**cards[2], "label": "Sắp hết (<10)", "value": stock[0]["sap"],
                    "trend": "ngưỡng tạm 10 đơn vị"}
    return cards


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


@router.get("/inventory-real")
def inventory_real():
    """Tồn kho thuốc thật — gold mart."""
    return query_or(
        "SELECT ten_thuoc, don_vi_tinh, ton_kho "
        "FROM mart_inventory_status", [])


@router.get("/pharmacy-revenue")
def pharmacy_revenue():
    """Doanh thu thuốc theo ngày — gold mart thật."""
    return query_or(
        "SELECT date_key, year, month, so_phieu, doanh_thu_thuoc "
        "FROM mart_pharmacy_revenue ORDER BY date_key DESC LIMIT 30", [])


@router.get("/consumption")
def consumption():
    """Tiêu thụ thuốc (top theo tiền) — gold mart thật."""
    return query_or(
        "SELECT ten_thuoc, hoat_chat, tong_so_luong, tong_tien "
        "FROM mart_drug_consumption", [])
