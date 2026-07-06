from fastapi import APIRouter, Query

from . import data
from app.shared.trino_client import query_or

router = APIRouter(prefix="/api/v1/m08", tags=["M08 · Tài sản & Thiết bị"])


@router.get("/kpis")
def kpis():
    """Card tổng thiết bị = số thật từ dim_equipment; MTBF/MTTR/PM chưa có nguồn → mock."""
    cards = [dict(c) for c in data.KPIS]
    rows = query_or("SELECT count(*) AS n FROM dim_equipment", None)
    if rows:
        cards[0] = {**cards[0], "value": rows[0]["n"], "trend": "máy trong danh mục HIS"}
    return cards


@router.get("/equipment")
def equipment(q: str | None = Query(None, description="Tìm theo tên thiết bị")):
    """Danh mục thiết bị y tế thật từ dim_equipment."""
    where = ""
    if q:
        safe = q.replace("'", "''")
        where = f"WHERE lower(ten_thiet_bi) LIKE lower('%{safe}%') "
    return query_or(
        "SELECT equipmentid, ten_thiet_bi, ky_hieu, ma_may, congty_sx, nuoc_sx, "
        "nam_sx, nam_su_dung FROM dim_equipment "
        + where +
        "ORDER BY equipmentid LIMIT 100", [])


@router.get("/lifecycle")
def lifecycle():
    """Thiết bị theo 6 giai đoạn lifecycle."""
    return data.LIFECYCLE


@router.get("/rtls")
def rtls():
    """RFID/RTLS — vị trí thiết bị di động realtime."""
    return data.RTLS


@router.get("/maintenance")
def maintenance():
    """Lịch bảo trì phòng ngừa (PM) 30 ngày tới."""
    return data.MAINTENANCE_SCHEDULE
