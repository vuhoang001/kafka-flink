from fastapi import APIRouter

from . import data
from app.shared.trino_client import query_or

router = APIRouter(prefix="/api/v1/m04", tags=["M04 · Phẫu thuật & Gây mê"])


@router.get("/kpis")
def kpis():
    """Card ca mổ + tỷ lệ tai biến = số thật toàn kỳ dữ liệu; phòng mổ realtime giữ mock."""
    cards = [dict(c) for c in data.KPIS]
    rows = query_or(
        "SELECT sum(so_ca_mo) AS ca, sum(so_tai_bien) AS tai_bien "
        "FROM mart_surgery_stats", None)
    if rows and rows[0]["ca"]:
        r = rows[0]
        cards[2] = {**cards[2], "label": "Tổng ca mổ (kỳ dữ liệu)",
                    "value": int(r["ca"]), "trend": f"{int(r['tai_bien'])} ca tai biến"}
        cards[3] = {**cards[3], "label": "Tỷ lệ tai biến",
                    "value": round(r["tai_bien"] / r["ca"] * 100, 2), "unit": "%",
                    "trend": "Chuẩn <3%"}
    return cards


@router.get("/operating-rooms")
def operating_rooms():
    """Trạng thái 8 phòng mổ realtime."""
    return data.OPERATING_ROOMS


@router.get("/active-surgery")
def active_surgery():
    """Timeline ca mổ đang diễn ra (OR-05 · CABG)."""
    return data.ACTIVE_SURGERY_TIMELINE


@router.get("/supplies")
def supplies():
    """Vật tư phòng mổ — kiểm kê tự động."""
    return data.OR_SUPPLIES


@router.get("/stats-by-department")
def stats_by_department():
    """Số ca mổ, thời lượng, tai biến theo khoa — gold mart thật."""
    return query_or(
        "SELECT departmentname, so_ca_mo, phut_mo_tb, so_tai_bien, so_tu_vong "
        "FROM mart_surgery_stats", [])
