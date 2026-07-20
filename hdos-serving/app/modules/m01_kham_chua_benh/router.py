"""M01 Khám chữa bệnh — đọc từ data mart `polaris.hdos_dm`.

Các bảng ở đó dựng từ luồng ingest của ta (fact_kham_chua_benh + 6 dim) và được
đặt tên trùng luôn tên endpoint: `kpis`, `visits_by_department`, `emergency_cases`,
`clinic_rooms`, `flow_daily`. Nên router này gần như chỉ là lớp map cột → shape
JSON, không tính toán gì thêm — mọi phép đo (chờ khám TB, chờ max, số ca cấp cứu)
đã tính sẵn ở tầng mart bằng hiệu các mốc `time_*`.

KHÔNG PHẢI REALTIME. Mart chốt theo ngày; "hôm nay" ở đây là `max(ngay)` trong
bảng — ngày mới nhất có dữ liệu, và nó là ngày ĐANG DỞ (lượt khám của giờ chưa
tới thì chưa tồn tại). Vì vậy luôn trả kèm `ngay` để frontend ghi rõ mốc, đừng
bao giờ hiển thị "hiện tại".

`/forecast` vẫn là mock: mart chốt theo NGÀY, không giữ phân bố theo giờ, nên
không dựng được dự báo 4 giờ tới. Bịa ra thì tệ hơn là để mock.
"""

from fastapi import APIRouter, Query

from app.shared import gold
from app.shared.trino_client import dmy, query_or

from . import data

router = APIRouter(prefix="/api/v1/m01", tags=["M01 · Khám chữa bệnh"])

DM = gold.DM


def _ngay_moi_nhat(table: str) -> str:
    return f"(SELECT max(ngay) FROM {DM}.{table})"


def _ngay_filter(table: str, ngay: str | None) -> str:
    """WHERE theo ngày: có tham số thì dùng, không thì lấy ngày mới nhất."""
    if ngay:
        return f"WHERE ngay = DATE '{gold.safe_date(ngay, 'ngay')}'"
    return f"WHERE ngay = {_ngay_moi_nhat(table)}"


# ── KPI cards ────────────────────────────────────────────────────────────────
#
# Bảng `kpis` lưu dạng dọc (mỗi dòng một metric), frontend cần card ngang → pivot
# ở đây. Thứ tự trong list là thứ tự card hiển thị.
#
# Đã bỏ card Triage P1/P2/P3: HIS Việt Nam không phân loại mức độ ưu tiên, thay
# bằng số ca cấp cứu.
_CARDS = ["tong_luot_kham", "cho_kham_tb", "cho_max", "cap_cuu"]

# Ngưỡng (cảnh báo, nguy) tính bằng phút cho các metric thời gian chờ.
_NGUONG = {"cho_kham_tb": (15, 30), "cho_max": (60, 120)}


def _status(key: str, value: float) -> str:
    canh_bao, nguy = _NGUONG.get(key, (None, None))
    if canh_bao is None:
        return "info"
    if value >= nguy:
        return "critical"
    if value > canh_bao:
        return "warning"
    return "info"


@router.get("/kpis")
def kpis():
    """4 KPI của ngày mới nhất, kèm so sánh với ngày liền trước."""
    rows = query_or(
        f"SELECT ngay, metric_key, label, value, unit FROM {DM}.kpis "
        f"WHERE ngay IN (SELECT ngay FROM (SELECT DISTINCT ngay FROM {DM}.kpis "
        f"                                 ORDER BY ngay DESC LIMIT 2)) "
        f"ORDER BY ngay DESC", None)
    if not rows:
        return data.KPIS

    ngay_moi = max(r["ngay"] for r in rows)
    nay = {r["metric_key"]: r for r in rows if r["ngay"] == ngay_moi}
    truoc = {r["metric_key"]: r for r in rows if r["ngay"] != ngay_moi}

    cards = []
    for key in _CARDS:
        r = nay.get(key)
        if r is None:
            continue
        gia_tri = r["value"] or 0

        # Ngày mới nhất là ngày ĐANG DỞ nên luôn thấp hơn ngày đủ — so sánh theo
        # % sẽ ra "▼ 30%", đọc như sụt giảm nghiệp vụ trong khi chỉ là chưa hết
        # ngày. Dùng chênh lệch tuyệt đối và luôn kèm ngày để thấy rõ bối cảnh.
        truoc_r = truoc.get(key)
        if truoc_r and truoc_r["value"] is not None:
            delta = gia_tri - truoc_r["value"]
            don_vi = f" {r['unit']}" if r["unit"] else ""
            trend = (f"{'▲' if delta >= 0 else '▼'} {abs(delta):.0f}{don_vi} "
                     f"so với hôm trước · ngày {dmy(ngay_moi)}")
        else:
            trend = f"ngày {dmy(ngay_moi)}"

        cards.append({
            "label": r["label"],
            "value": round(gia_tri),
            "unit": r["unit"] or None,
            "trend": trend,
            "status": _status(key, gia_tri),
        })
    return cards


@router.get("/visits-by-department")
def visits_by_department(
    dept: str | None = Query(None, description="Lọc theo tên phòng ban (khớp một phần, không phân biệt hoa thường)"),
    ngay: str | None = Query(None, description="Ngày YYYY-MM-DD; bỏ trống = ngày mới nhất"),
    limit: int = Query(50, ge=1, le=500),
):
    """Lượt khám / chờ trung bình / số ca cấp cứu theo phòng ban."""
    where = _ngay_filter("visits_by_department", ngay)
    if dept:
        where += f" AND lower(ten_phong_ban) LIKE lower('%{gold.safe_str(dept)}%')"
    return query_or(
        f"SELECT ngay, ma_phong_ban, ten_phong_ban, luot_kham, "
        f"       CAST(cho_tb_phut AS integer) AS cho_tb_phut, cap_cuu "
        f"FROM {DM}.visits_by_department {where} "
        f"ORDER BY luot_kham DESC LIMIT {gold.safe_limit(limit, 50)}", [])


@router.get("/clinic-rooms")
def clinic_rooms(ngay: str | None = Query(None, description="Ngày YYYY-MM-DD; bỏ trống = ngày mới nhất")):
    """Tải theo phòng khám: danh mục phòng + lượt khám và chờ trung bình ngày đó.

    `clinic_rooms` chỉ là danh mục (27 phòng, không có số đo) nên phải LEFT JOIN
    sang `visits_by_department` mới ra tải thực tế. LEFT JOIN để phòng không phát
    sinh lượt khám nào vẫn hiện với luot_kham = 0 thay vì biến mất — phòng vắng
    cũng là thông tin.
    """
    ngay_sql = (f"DATE '{gold.safe_date(ngay, 'ngay')}'" if ngay
                else _ngay_moi_nhat("visits_by_department"))
    return query_or(
        f"SELECT r.ma_phong_ban, r.ten_phong_ban, r.loai_phong_ban, r.so_giuong, "
        f"       coalesce(v.luot_kham, 0) AS luot_kham, "
        f"       CAST(v.cho_tb_phut AS integer) AS cho_tb_phut, "
        f"       coalesce(v.cap_cuu, 0) AS cap_cuu "
        f"FROM {DM}.clinic_rooms r "
        f"LEFT JOIN {DM}.visits_by_department v "
        f"       ON v.ma_phong_ban = r.ma_phong_ban AND v.ngay = {ngay_sql} "
        f"ORDER BY coalesce(v.luot_kham, 0) DESC", data.CLINIC_ROOMS)


@router.get("/emergency-cases")
def emergency_cases(
    ngay: str | None = Query(None, description="Ngày YYYY-MM-DD; bỏ trống = ngày mới nhất"),
    limit: int = Query(50, ge=1, le=500),
):
    """Danh sách ca cấp cứu trong ngày.

    Không có cột triage P1/P2/P3 — HIS Việt Nam không phân loại mức độ ưu tiên,
    đây là điều partner đã xác nhận và frontend cũng gỡ card Triage. `trang_thai`
    suy từ time_hoan_thanh: chưa có mốc đó nghĩa là ca chưa xong.
    """
    return query_or(
        f"SELECT ngay, so_kham_benh_id, ma_benh_nhan, ten_benh_nhan, "
        f"       ma_nhan_vien, ten_bac_si, ma_phong_ban, ten_phong_ban, "
        f"       time_dang_ky_kham, time_hoan_thanh, "
        f"       CASE WHEN time_hoan_thanh IS NULL THEN 'Đang xử lý' "
        f"            ELSE 'Đã hoàn thành' END AS trang_thai "
        f"FROM {DM}.emergency_cases {_ngay_filter('emergency_cases', ngay)} "
        f"ORDER BY time_dang_ky_kham DESC LIMIT {gold.safe_limit(limit, 50)}", [])


@router.get("/patient-flow")
def patient_flow(ngay: str | None = Query(None, description="Ngày YYYY-MM-DD; bỏ trống = ngày mới nhất")):
    """Dòng chảy bệnh nhân trong ngày — số lượt ở từng trạng thái khám."""
    rows = query_or(
        f"SELECT ngay, trang_thai_kham_id, trang_thai_kham_desc, so_luong "
        f"FROM {DM}.flow_daily {_ngay_filter('flow_daily', ngay)} "
        f"ORDER BY trang_thai_kham_id", None)
    if not rows:
        return {"stages": data.PATIENT_FLOW, "avg_tat_minutes": 23}
    return {
        "ngay": rows[0]["ngay"],
        "tong": sum(r["so_luong"] for r in rows),
        "stages": [{"stage": r["trang_thai_kham_desc"], "count": r["so_luong"]} for r in rows],
    }


@router.get("/flow-daily")
def flow_daily(
    from_date: str | None = Query(None, alias="from", description="Từ ngày (YYYY-MM-DD)"),
    to_date: str | None = Query(None, alias="to", description="Đến ngày (YYYY-MM-DD)"),
    order: str = Query("asc", pattern="^(asc|desc)$", description="Thứ tự theo ngày"),
):
    """Lượt khám theo ngày, tách theo trạng thái — để vẽ line/stacked chart.

    Mart lưu dạng dọc (mỗi ngày × mỗi trạng thái một dòng); pivot sang ngang ngay
    trong SQL để frontend vẽ thẳng, khỏi gom lại ở client.
    """
    conds = []
    if f := gold.safe_date(from_date, "from"):
        conds.append(f"ngay >= DATE '{f}'")
    if t := gold.safe_date(to_date, "to"):
        conds.append(f"ngay <= DATE '{t}'")
    where = f"WHERE {' AND '.join(conds)} " if conds else ""

    return query_or(
        f"SELECT ngay, "
        f"       sum(if(trang_thai_kham_id = 1, so_luong, 0)) AS dang_cho, "
        f"       sum(if(trang_thai_kham_id = 2, so_luong, 0)) AS dang_kham, "
        f"       sum(if(trang_thai_kham_id = 3, so_luong, 0)) AS da_kham, "
        f"       sum(so_luong) AS tong "
        f"FROM {DM}.flow_daily {where}"
        f"GROUP BY ngay ORDER BY ngay {order.upper()}", [])


@router.get("/forecast")
def forecast():
    """Dự báo lượt khám 4 giờ tới — CÒN LÀ MOCK.

    Mart chốt theo ngày, không giữ phân bố theo giờ nên không tính được. Muốn làm
    thật thì tầng mart phải thêm bảng theo giờ, lấy từ `hour(time_dang_ky_kham)`
    của fact_kham_chua_benh — dữ liệu đã có sẵn, chỉ thiếu bảng tổng hợp.
    """
    return {"hourly": data.FORECAST, "peak_hour": "13:00", "is_mock": True}
