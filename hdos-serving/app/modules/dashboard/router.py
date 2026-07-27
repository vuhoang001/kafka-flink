from fastapi import APIRouter, Query

from app.shared import data as shared
from app.shared import gold
from app.shared.trino_client import dmy, query_or
from . import data

router = APIRouter(prefix="/api/v1/dashboard", tags=["Executive Dashboard"])


@router.get("/kpis")
def kpis():
    """6 KPI chính — lượt khám & doanh thu lấy từ gold mart (ngày mới nhất có data),
    các card chưa có nguồn thật giữ mock."""
    cards = [dict(c) for c in data.KPIS]
    flow = query_or(
        "SELECT date_key, so_luot_kham FROM mart_patient_flow_daily "
        "ORDER BY date_key DESC LIMIT 2", None)
    if flow:
        trend = f"ngày {dmy(flow[0]['date_key'])}"
        if len(flow) > 1 and flow[1]["so_luot_kham"]:
            pct = (flow[0]["so_luot_kham"] - flow[1]["so_luot_kham"]) / flow[1]["so_luot_kham"] * 100
            trend = f"{'▲' if pct >= 0 else '▼'} {abs(pct):.0f}% so hôm trước · {trend}"
        cards[0] = {**cards[0], "value": flow[0]["so_luot_kham"], "trend": trend}
    rev = query_or(
        "SELECT date_key, doanh_thu FROM mart_revenue_daily "
        "ORDER BY date_key DESC LIMIT 1", None)
    if rev:
        cards[1] = {**cards[1], "value": round(rev[0]["doanh_thu"] / 1e9, 2),
                    "trend": f"ngày {dmy(rev[0]['date_key'])}"}

    # BN nội trú + BOR toàn viện — số thật từ fact_bed_stay × dim_department.
    # Mốc ngày gắn vào trend: dữ liệu HIS dừng ~11/06, ghi "hôm nay" là nói dối.
    depts = gold.with_bor(gold.bed_occupancy())
    if depts:
        asof = gold.census_date()
        moc = f" · census {asof}" if asof else ""
        dang_nam = sum(d["occupied"] for d in depts)
        cards[2] = {**cards[2], "value": dang_nam,
                    "trend": f"{len(depts)} khoa nội trú{moc}"}
        bor = gold.bor_toan_vien(depts)
        if bor is not None:
            cao = max(depts, key=lambda d: d["bor_pct"])
            cards[3] = {**cards[3], "value": bor,
                        "trend": f"cao nhất {cao['name']} {cao['bor_pct']}%"}

    # ĐÃ BỎ card thứ 7 "Tổng bệnh nhân" (27/07/2026). Nó đếm
    # `iceberg.hdos_bronze.patient_cdc` — cả catalog `iceberg` lẫn luồng CDC
    # (Debezium → Kafka → Flink → bronze) đều đã gỡ khỏi hệ thống. Query luôn hỏng,
    # `query_or` nuốt lỗi trả None nên người dùng không thấy gì, nhưng mỗi lần mở
    # dashboard lại đẻ một dòng lỗi Trino trong log — che mất lỗi thật.
    # Muốn dựng lại tile này thì đếm trên `dim_benh_nhan` ở silver, đừng trỏ bronze.
    return cards


@router.get("/bed-occupancy")
def bed_occupancy(
    dept: str | None = Query(None, description="Lọc theo tên khoa (khớp một phần)"),
    type: str | None = Query(None, description="Nhóm khoa: critical / ob / peds / surg / med"),
    min_bor: int | None = Query(None, ge=0, le=100, description="Chỉ khoa có BOR >= N%"),
):
    """Công suất giường theo khoa — số thật (13 khoa có so_giuong > 0).

    Giữ nguyên shape mock (name/beds/occupied/type/bor_pct) → frontend không sửa gì.
    Warehouse chưa sẵn sàng thì rơi về mock cũ.

    Lọc bằng Python (13 dòng, không đáng đẩy xuống SQL).
    """
    rows = gold.with_bor(gold.bed_occupancy() or shared.DEPTS)
    if dept:
        rows = [d for d in rows if dept.lower() in d["name"].lower()]
    if type:
        rows = [d for d in rows if d["type"] == type.lower()]
    if min_bor is not None:
        rows = [d for d in rows if d["bor_pct"] >= min_bor]
    return rows


@router.get("/alerts")
def alerts():
    """Cảnh báo đang kích hoạt (top 4 trên dashboard)."""
    return shared.ALERTS[:4]


@router.get("/patient-flow")
def patient_flow():
    """Dòng bệnh nhân hôm nay."""
    return {"stages": data.PATIENT_FLOW, "avg_tat_minutes": 23, "refresh": "5 phút"}


@router.get("/revenue")
def revenue():
    """Cơ cấu doanh thu — số thật từ gold mart, map về đúng shape mock
    (source/actual_pct/plan_pct); plan_pct lấy theo kế hoạch mock nếu trùng tên."""
    rows = query_or(
        "SELECT ten_doi_tuong AS source, doanh_thu "
        "FROM mart_revenue_by_service_object ORDER BY doanh_thu DESC",
        None,
    )
    if rows:
        total = sum(r["doanh_thu"] for r in rows) or 1
        plan = {b["source"]: b["plan_pct"] for b in data.REVENUE_BREAKDOWN}
        breakdown = [
            {"source": r["source"],
             "actual_pct": round(r["doanh_thu"] / total * 100, 1),
             "plan_pct": plan.get(r["source"], round(r["doanh_thu"] / total * 100, 1))}
            for r in rows
        ]
    else:
        breakdown = data.REVENUE_BREAKDOWN
    summary = dict(data.REVENUE_SUMMARY)
    rev = query_or(
        "SELECT date_key, doanh_thu FROM mart_revenue_daily "
        "ORDER BY date_key DESC LIMIT 1", None)
    if rev:
        summary["today_billion"] = round(rev[0]["doanh_thu"] / 1e9, 2)
        summary["note"] = f"Doanh thu ngày {dmy(rev[0]['date_key'])} · gold mart"
    return {"breakdown": breakdown, **summary}


@router.get("/ems")
def ems():
    """Tóm tắt xe cấp cứu 115 (top 4)."""
    return shared.EMS_VEHICLES[:4]


@router.get("/pathways")
def pathways():
    """Clinical Pathway compliance (top 4)."""
    return shared.PATHWAYS[:4]


@router.get("/population-health")
def population_health():
    """Population Health registry (top 5)."""
    return shared.REGISTRIES[:5]
