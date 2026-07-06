from fastapi import APIRouter

from . import data
from app.shared.trino_client import dmy, query_or

router = APIRouter(prefix="/api/v1/m03", tags=["M03 · Cận lâm sàng (XN + CĐHA)"])


@router.get("/lab/kpis")
def lab_kpis():
    """Card số XN = số thật ngày mới nhất; TAT thật chỉ có ở số ít dòng testdate sạch."""
    cards = [dict(c) for c in data.LAB_KPIS]
    rows = query_or(
        "SELECT date_key, so_xet_nghiem, tat_phut_tb FROM mart_lab_kpi "
        "ORDER BY date_key DESC LIMIT 1", None)
    if rows:
        r = rows[0]
        cards[0] = {**cards[0], "label": "Xét nghiệm trong ngày",
                    "value": r["so_xet_nghiem"], "trend": f"ngày {dmy(r['date_key'])}"}
        if r["tat_phut_tb"] is not None:
            cards[1] = {**cards[1], "label": "TAT xét nghiệm TB",
                        "value": r["tat_phut_tb"], "unit": "phút",
                        "trend": f"ngày {dmy(r['date_key'])}"}
    return cards


@router.get("/lab/critical-values")
def critical_values():
    """Critical Values cần xác nhận trong 30 phút."""
    return data.CRITICAL_VALUES


@router.get("/lab/tat")
def tat():
    """TAT theo loại xét nghiệm (phút)."""
    return data.TAT_BY_TYPE


@router.get("/lab/sample-pipeline")
def sample_pipeline():
    """Trạng thái mẫu realtime + chỉ số chất lượng mẫu."""
    return {"stages": data.SAMPLE_PIPELINE, **data.SAMPLE_QUALITY}


@router.get("/radiology/kpis")
def rad_kpis():
    """Card số ca + TAT CĐHA = số thật ngày mới nhất; PACS/hàng chờ giữ mock."""
    cards = [dict(c) for c in data.RAD_KPIS]
    rows = query_or(
        "SELECT date_key, so_ca_cdha, phut_tra_kq_tb FROM mart_radiology_kpi "
        "ORDER BY date_key DESC LIMIT 1", None)
    if rows:
        r = rows[0]
        cards[0] = {**cards[0], "label": "Ca CĐHA trong ngày",
                    "value": r["so_ca_cdha"], "trend": f"ngày {dmy(r['date_key'])}"}
        if r["phut_tra_kq_tb"] is not None:
            cards[1] = {**cards[1], "label": "TG trả kết quả TB",
                        "value": round(r["phut_tra_kq_tb"] / 60, 1), "unit": "h",
                        "trend": f"ngày {dmy(r['date_key'])}"}
    return cards


@router.get("/radiology/orders")
def imaging_orders():
    """Chỉ định CĐHA đang xử lý."""
    return data.IMAGING_ORDERS


@router.get("/ai/kpis")
def ai_kpis():
    return data.AI_KPIS


@router.get("/ai/flags")
def ai_flags():
    """Phim có AI flag — ưu tiên BS đọc."""
    return data.AI_FLAGS


@router.get("/lab/kpi-daily")
def lab_kpi_daily():
    """Số xét nghiệm + TAT trung bình theo ngày — gold mart thật."""
    return query_or(
        "SELECT date_key, so_xet_nghiem, tat_phut_tb "
        "FROM mart_lab_kpi ORDER BY date_key DESC LIMIT 30", [])


@router.get("/radiology/kpi-daily")
def radiology_kpi_daily():
    """Số ca CĐHA + thời gian trả kết quả theo ngày — gold mart thật."""
    return query_or(
        "SELECT date_key, so_ca_cdha, phut_tra_kq_tb "
        "FROM mart_radiology_kpi ORDER BY date_key DESC LIMIT 30", [])
