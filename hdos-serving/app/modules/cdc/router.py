"""CDC realtime — bằng chứng dữ liệu HIS đang chảy về warehouse gần thời gian thực.

Tất cả số liệu đọc từ Trino (giống các module khác) — KHÔNG gọi Flink/Kafka Connect.

Độ tươi lấy từ metadata Iceberg (`patient_cdc$snapshots`): mỗi lần Flink checkpoint
xong và commit, Iceberg sinh 1 snapshot kèm `committed_at`. Đó là bằng chứng thật
"lần cuối CDC ghi xuống là lúc nào", không phải suy đoán.
"""

from fastapi import APIRouter

from app.shared.trino_client import query_or
from . import data

router = APIRouter(prefix="/api/v1/cdc", tags=["CDC Realtime"])

T = data.CDC_TABLE
SNAP = 'iceberg.hdos_bronze."patient_cdc$snapshots"'


def _metrics():
    """Số bản ghi + độ trễ kể từ lần commit gần nhất. None nếu chưa đọc được."""
    rows = query_or(f"SELECT count(*) AS so_ban_ghi FROM {T}", None)
    snap = query_or(
        f"SELECT date_diff('second', max(committed_at), current_timestamp) AS lag_giay, "
        f"       count(*) AS so_lan_dong_bo, "
        # ÉP UTC: committed_at mặc định trả theo timezone session của Trino
        # (Asia/Bangkok), còn cột `version` là giờ nguồn HIS (UTC). Không ép thì
        # frontend hiện 2 mốc lệch nhau 7 tiếng.
        f"       cast(max(committed_at) AT TIME ZONE 'UTC' AS varchar) AS lan_cuoi "
        f"FROM {SNAP}", None)
    if not rows or not snap:
        return None
    return {
        "so_ban_ghi":     rows[0]["so_ban_ghi"],
        "lag_giay":       snap[0]["lag_giay"],
        "so_lan_dong_bo": snap[0]["so_lan_dong_bo"],
        "lan_cuoi":       snap[0]["lan_cuoi"],
    }


def _health(lag):
    """Xanh/vàng theo độ trễ. KHÔNG báo đỏ chỉ vì bảng im lặng — HIS không ai sửa
    gì thì Flink không commit, đó là bình thường chứ không phải hỏng."""
    if lag is None:
        return "warning", "chưa đọc được warehouse"
    if lag < data.FRESH_SECONDS:
        return "success", f"đồng bộ {_phut(lag)} trước"
    if lag < data.STALE_SECONDS:
        return "info", f"lần cuối {_phut(lag)} trước"
    return "warning", f"im lặng {_phut(lag)} — kiểm tra pipeline"


def _phut(giay):
    if giay < 60:
        return f"{int(giay)} giây"
    if giay < 3600:
        return f"{int(giay // 60)} phút"
    return f"{int(giay // 3600)} giờ"


@router.get("/card")
def card():
    """1 KPI card để chèn thẳng vào dãy tile của Executive Dashboard.

    Cùng shape với /api/v1/dashboard/kpis → frontend dùng lại component cũ.
    """
    m = _metrics()
    if not m:
        return data.FALLBACK_CARD
    status, trend = _health(m["lag_giay"])
    return {
        "label":  "CDC bệnh nhân (realtime)",
        "value":  m["so_ban_ghi"],
        "unit":   "bản ghi",
        "trend":  trend,
        "status": status,
    }


@router.get("/status")
def status():
    """Chi tiết cho panel: metric + 5 chặng pipeline + nguồn/đích."""
    m = _metrics()
    st, trend = _health(m["lag_giay"] if m else None)
    return {
        "nguon":        data.SRC_TABLE,
        "dich":         data.CDC_TABLE,
        "trang_thai":   st,
        "mo_ta":        trend,
        "so_ban_ghi":   m["so_ban_ghi"] if m else None,
        "lag_giay":     m["lag_giay"] if m else None,
        "dong_bo_cuoi": m["lan_cuoi"] if m else None,
        "so_lan_dong_bo": m["so_lan_dong_bo"] if m else None,
        "cac_chang":    data.STAGES,
    }


@router.get("/activity")
def activity(limit: int = 10):
    """Dòng thời gian CDC: mỗi lần Flink commit = 1 snapshot Iceberg.

    `ban_ghi_moi` = số bản ghi ghi xuống lần đó (INSERT hoặc UPDATE đều tính, vì
    upsert ghi lại cả dòng). Snapshot 0 bản ghi là commit metadata, không phải lỗi.
    """
    rows = query_or(
        f"SELECT cast(committed_at AT TIME ZONE 'UTC' AS varchar) AS luc, "
        f"       COALESCE(CAST(element_at(summary,'added-records') AS integer), 0) AS ban_ghi_moi, "
        f"       COALESCE(CAST(element_at(summary,'deleted-records') AS integer), 0) AS ban_ghi_xoa "
        f"FROM {SNAP} ORDER BY committed_at DESC LIMIT {int(limit)}", [])
    return rows


@router.get("/recent-changes")
def recent_changes(limit: int = 10):
    """Bệnh nhân thay đổi gần nhất (theo cột `version` do HIS tự cập nhật).

    LƯU Ý: chỉ thấy được bệnh nhân mà HIS có set `version`. Dòng từ snapshot ban
    đầu để NULL → không xuất hiện ở đây. Đây là feed "có gì mới", không phải
    danh sách đầy đủ.
    """
    rows = query_or(
        f"SELECT patientid, patientcode, birthdayyear, "
        f"       cast(version AS varchar) AS thoi_diem "
        f"FROM {T} WHERE version IS NOT NULL "
        f"ORDER BY version DESC LIMIT {int(limit)}", [])
    return rows
