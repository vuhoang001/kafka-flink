import copy

from fastapi import APIRouter, HTTPException

from . import data
from app.shared.trino_client import query_or

router = APIRouter(prefix="/api/v1/m14", tags=["M14 · Executive KPI"])


def _patch(kpis, name, actual, trend=None):
    """Thay 'actual' của 1 KPI theo tên, giữ nguyên shape."""
    for k in kpis:
        if k["kpi"] == name:
            k["actual"] = actual
            if trend is not None:
                k["trend"] = trend
            break


def _real_groups():
    """KPI_GROUPS với các chỉ số tính được từ gold marts thay bằng số thật."""
    groups = copy.deepcopy(data.KPI_GROUPS)

    # Nhóm A — tử vong PTTT (proxy mortality; warehouse chưa có tử vong toàn viện).
    surg = query_or(
        "SELECT sum(so_ca_mo) AS ca, sum(so_tu_vong) AS tu_vong "
        "FROM mart_surgery_stats", None)
    if surg and surg[0]["ca"]:
        pct = surg[0]["tu_vong"] / surg[0]["ca"] * 100
        _patch(groups["clinical_quality"]["kpis"], "Mortality Rate",
               f"{pct:.1f}% (PTTT)", f"{int(surg[0]['tu_vong'])}/{int(surg[0]['ca'])} ca")

    # Nhóm B — ALOS bình quân gia quyền theo số đợt điều trị.
    los = query_or(
        "SELECT sum(so_dot_dieu_tri * los_trung_binh) / sum(so_dot_dieu_tri) AS alos "
        "FROM mart_inpatient_los", None)
    if los and los[0]["alos"] is not None:
        _patch(groups["operational"]["kpis"], "ALOS",
               f"{los[0]['alos']:.1f} ngày", "từ gold mart")

    # Nhóm C — chi phí/lượt khám = tổng doanh thu / tổng lượt (kỳ dữ liệu).
    rev = query_or("SELECT sum(doanh_thu) AS dt FROM mart_revenue_daily", None)
    flow = query_or("SELECT sum(so_luot_kham) AS n FROM mart_patient_flow_daily", None)
    if rev and flow and rev[0]["dt"] and flow[0]["n"]:
        cpp = rev[0]["dt"] / flow[0]["n"] / 1e6
        _patch(groups["financial"]["kpis"], "Cost per Patient",
               f"{cpp:.1f} tr", f"{int(flow[0]['n'])} lượt · kỳ dữ liệu")

    return groups


@router.get("/kpi-groups")
def kpi_groups():
    """20 KPI chiến lược, 4 nhóm — Mortality/ALOS/Cost per Patient là số thật,
    còn lại mock (NPS, EBITDA... chưa có nguồn trong warehouse)."""
    return _real_groups()


@router.get("/kpi-groups/{group}")
def kpi_group(group: str):
    """Một nhóm KPI: clinical_quality / operational / financial / experience."""
    groups = _real_groups()
    if group not in groups:
        raise HTTPException(404, f"Nhóm không tồn tại. Chọn: {list(groups)}")
    return groups[group]
