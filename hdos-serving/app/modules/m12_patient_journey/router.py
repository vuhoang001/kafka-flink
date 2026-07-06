from fastapi import APIRouter

from . import data
from app.shared.trino_client import dmy, query_or

router = APIRouter(prefix="/api/v1/m12", tags=["M12 · Patient Journey"])


def _visit_detail(v):
    """1 dòng mart_patient_journey → mô tả ngắn cho visit_history."""
    parts = [f"{v['so_chi_dinh']} chỉ định"]
    if v["co_noi_tru"]:
        parts.append("nội trú")
    if v["co_phau_thuat"]:
        parts.append("phẫu thuật")
    if v["so_don_thuoc"]:
        parts.append(f"{v['so_don_thuoc']} đơn thuốc")
    return " · ".join(parts)


@router.get("/kpis")
def kpis():
    return data.KPIS


@router.get("/journey-stages")
def journey_stages():
    """Hành trình bệnh nhân 7 giai đoạn."""
    return data.JOURNEY_STAGES


@router.get("/channels")
def channels():
    """Kênh tương tác Omni-channel."""
    return data.CHANNELS


@router.get("/nps-touchpoints")
def nps_touchpoints():
    """NPS theo điểm chạm."""
    return data.NPS_TOUCHPOINTS


@router.get("/journey/{patientid}")
def journey(patientid: int):
    """Lịch sử lượt khám thật của 1 bệnh nhân — từ mart_patient_journey."""
    return query_or(
        "SELECT patientrecordid, date_key, tongchiphi, so_chi_dinh, "
        "co_noi_tru, co_phau_thuat, so_don_thuoc "
        f"FROM mart_patient_journey WHERE patientid = {int(patientid)} "
        "ORDER BY date_key DESC LIMIT 50", [])


@router.get("/customer-360")
def customer_360():
    """Customer 360 — BN có nhiều lượt khám nhất trong warehouse, map về shape mock.
    Nhân khẩu (tên/tuổi/địa chỉ) không có trong warehouse (PII strip) → ẩn danh."""
    top = query_or(
        "SELECT patientid, count(*) AS n, sum(tongchiphi) AS tong_chi_phi "
        "FROM mart_patient_journey GROUP BY patientid "
        "ORDER BY n DESC LIMIT 1", None)
    if not top:
        return data.CUSTOMER_360
    p = top[0]
    visits = query_or(
        "SELECT date_key, tongchiphi, so_chi_dinh, co_noi_tru, co_phau_thuat, so_don_thuoc "
        f"FROM mart_patient_journey WHERE patientid = {int(p['patientid'])} "
        "ORDER BY date_key DESC LIMIT 5", [])
    profile = dict(data.CUSTOMER_360)
    profile.update({
        "name": f"BN ẩn danh #{p['patientid']}",
        "mrn": str(p["patientid"]),
        "age": None, "gender": None, "cccd": None, "bhyt": None, "address": None,
        "visit_history": [
            {"date": dmy(v["date_key"]), "detail": _visit_detail(v)} for v in visits
        ],
        "total_visits_2y": p["n"],
        "ltv_estimate": f"{round((p['tong_chi_phi'] or 0) / 1e6, 1)} triệu VND",
        "recent_interactions": ["Dữ liệu tương tác App/Zalo chưa có trong warehouse"],
    })
    return profile
