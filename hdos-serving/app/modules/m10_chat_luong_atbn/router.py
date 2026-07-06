from fastapi import APIRouter

from . import data
from app.shared.trino_client import query_or

router = APIRouter(prefix="/api/v1/m10", tags=["M10 · Chất lượng & ATBN"])


@router.get("/kpis")
def kpis():
    """Card sự cố/an toàn PT = số thật từ mart_surgery_stats; tiêu chí BYT giữ mock.
    (istaibien nội trú trong HIS test = 0 toàn bộ → dùng tai biến/tử vong PTTT.)"""
    cards = [dict(c) for c in data.KPIS]
    rows = query_or(
        "SELECT sum(so_ca_mo) AS ca, sum(so_tai_bien) AS tai_bien, "
        "sum(so_tu_vong) AS tu_vong FROM mart_surgery_stats", None)
    if rows and rows[0]["ca"]:
        r = rows[0]
        cards[2] = {**cards[2], "label": "Tai biến PTTT (kỳ dữ liệu)",
                    "value": int(r["tai_bien"]),
                    "trend": f"{r['tai_bien'] / r['ca'] * 100:.1f}% của {int(r['ca'])} ca",
                    "status": "warning"}
        cards[3] = {**cards[3], "label": "Tử vong PTTT", "value": int(r["tu_vong"]),
                    "unit": "ca", "trend": f"{r['tu_vong'] / r['ca'] * 100:.1f}% số ca mổ",
                    "status": "critical"}
    return cards


@router.get("/surgery-safety")
def surgery_safety():
    """An toàn phẫu thuật theo khoa (ca mổ, tai biến, tử vong) — gold mart thật."""
    return query_or(
        "SELECT departmentname, so_ca_mo, so_tai_bien, so_tu_vong "
        "FROM mart_surgery_stats ORDER BY so_ca_mo DESC", [])


@router.get("/byt-criteria")
def byt_criteria():
    """83 tiêu chí BYT — top cần cải thiện."""
    return data.BYT_CRITERIA


@router.get("/hai")
def hai():
    """Kiểm soát nhiễm khuẩn HAI."""
    return {"metrics": data.HAI_METRICS, "note": data.HAI_NOTE}


@router.get("/incidents")
def incidents():
    """Sự cố y khoa & near-miss 30 ngày qua."""
    return data.INCIDENTS
