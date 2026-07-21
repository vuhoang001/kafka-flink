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

TÊN TRƯỜNG TRẢ VỀ GIỮ NGUYÊN NHƯ BẢN CŨ để frontend không phải sửa. Mart dùng
tên khác (ten_phong_ban, luot_kham, ...) nên mỗi endpoint có một lớp map, đặt
ngay trong SQL bằng `AS` để đọc phát thấy luôn cột nào ra trường nào.

Ba trường frontend đang đọc mà mart KHÔNG có nguồn — trả `null`, không bịa:

    doanh_thu, phan_bhyt   `hdos_dm` dựng từ luồng khám, không có dữ liệu viện phí
    so_benh_nhan           mart chỉ đếm lượt, không đếm bệnh nhân duy nhất

Muốn có thì phải bổ sung ở tầng mart, đừng chế ở đây.
"""

from fastapi import APIRouter, Query

from app.shared import gold
from app.shared.trino_client import dmy, query_or

from . import data

router = APIRouter(prefix="/api/v1/m01", tags=["M01 · Khám chữa bệnh"])

DM = gold.DM

# Silver của LUỒNG INGEST: bảng Iceberg (Parquet) do API ghi thẳng khi nhận dữ liệu
# (app/modules/ingest/silver.py). Nằm ở catalog local `iceberg` — tham chiếu ĐỦ TÊN
# vì kết nối Trino mặc định catalog `polaris`. Đây là dữ liệu MỚI NHẤT vừa bắn vào,
# chưa qua tầng mart Polaris — dùng để đối chiếu / xem realtime-ish ngay sau ingest.
SILVER = "iceberg.hdos_silver"

# Chờ khám (phút) = time_bat_dau_kham − time_dang_ky_kham; null khi chưa gọi vào khám.
_CHO_PHUT = "date_diff('minute', time_dang_ky_kham, time_bat_dau_kham)"
# Ngày nghiệp vụ = ngày đăng ký khám; "hôm nay" = ngày mới nhất có trong fact.
_NGAY_MOI_SILVER = (
    f"(SELECT max(date(time_dang_ky_kham)) FROM {SILVER}.fact_kham_chua_benh)"
)


def _ngay_moi_nhat(table: str) -> str:
    return f"(SELECT max(ngay) FROM {DM}.{table})"


def _ngay_filter(table: str, ngay: str | None) -> str:
    """WHERE theo ngày: có tham số thì dùng, không thì lấy ngày mới nhất."""
    if ngay:
        return f"WHERE ngay = DATE '{gold.safe_date(ngay, 'ngay')}'"
    return f"WHERE ngay = {_ngay_moi_nhat(table)}"


# ── KPI cards ────────────────────────────────────────────────────────────────
#
# 4 card của /kpis lấy từ HAI NGUỒN KHÁC NHAU (nên không gộp 1 query được):
#   "Tổng lượt khám"      ← iceberg.hdos_silver.fact_kham_chua_benh (đếm lượt ngày mới)
#   "Tổng số bệnh nhân"   ← iceberg.hdos_silver.dim_benh_nhan       (đếm bệnh nhân)
#   "Chờ khám TB" / "Ca cấp cứu" ← polaris.hdos_dm.kpis             (mart, lưu DỌC)
# List dưới là các card Polaris; 2 card iceberg dựng riêng.
#
# Đã bỏ card Triage P1/P2/P3 (HIS VN không phân loại ưu tiên) và card "Chờ max"
# (thay bằng "Tổng số bệnh nhân").
_CARDS_POLARIS = ["cho_kham_tb", "cap_cuu"]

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
    """4 KPI của ngày mới nhất. MỖI CARD MỘT NGUỒN, không gộp query được:

      1. "Tổng lượt khám"    ← iceberg.hdos_silver.fact_kham_chua_benh
      2. "Chờ khám TB"       ← polaris.hdos_dm.kpis
      3. "Tổng số bệnh nhân" ← iceberg.hdos_silver.dim_benh_nhan
      4. "Ca cấp cứu"        ← polaris.hdos_dm.kpis

    Dựng TỪNG card từ đúng nguồn của nó, rồi ghép lại theo đúng thứ tự hiển thị.
    """
    # ══ Card "Tổng lượt khám" — đếm lượt của ngày mới nhất trong fact silver ══
    card_luot_kham = None
    rows_luot = query_or(
        f"SELECT count(*)                       AS tong_luot_kham, "
        f"       max(date(time_dang_ky_kham))   AS ngay "
        f"FROM {SILVER}.fact_kham_chua_benh "
        f"WHERE date(time_dang_ky_kham) = "
        f"      (SELECT max(date(time_dang_ky_kham)) FROM {SILVER}.fact_kham_chua_benh)",
        None)
    if rows_luot and rows_luot[0]["tong_luot_kham"]:
        r = rows_luot[0]
        card_luot_kham = {}
        card_luot_kham["label"] = "Tổng lượt khám"
        card_luot_kham["value"] = round(r["tong_luot_kham"])
        card_luot_kham["trend"] = f"ngày {dmy(r['ngay'])}"
        card_luot_kham["status"] = _status("tong_luot_kham", r["tong_luot_kham"])

    # ══ Card "Tổng số bệnh nhân" — đếm bệnh nhân trong dim silver ═════════════
    # dim_benh_nhan đã upsert theo khoá nên count(*) là số bệnh nhân duy nhất.
    card_benh_nhan = None
    rows_bn = query_or(
        f"SELECT count(*) AS tong_benh_nhan FROM {SILVER}.dim_benh_nhan", None)
    if rows_bn and rows_bn[0]["tong_benh_nhan"]:
        so_bn = rows_bn[0]["tong_benh_nhan"]
        card_benh_nhan = {}
        card_benh_nhan["label"] = "Tổng số bệnh nhân"
        card_benh_nhan["value"] = round(so_bn)
        card_benh_nhan["trend"] = "toàn hệ thống"
        card_benh_nhan["status"] = _status("tong_benh_nhan", so_bn)

    # ══ Card "Chờ khám TB" + "Ca cấp cứu" — từ mart polaris (lưu DỌC) ═════════
    # Lấy 2 ngày gần nhất để tính chênh lệch so với hôm trước.
    card_polaris = {}   # metric_key -> card đã dựng
    rows_dm = query_or(
        f"SELECT ngay, metric_key, label, value, unit FROM {DM}.kpis "
        f"WHERE ngay IN (SELECT ngay FROM (SELECT DISTINCT ngay FROM {DM}.kpis "
        f"                                 ORDER BY ngay DESC LIMIT 2)) "
        f"ORDER BY ngay DESC", None)
    if rows_dm:
        # Tìm ngày mới nhất trong kết quả.
        ngay_moi = rows_dm[0]["ngay"]
        for r in rows_dm:
            if r["ngay"] > ngay_moi:
                ngay_moi = r["ngay"]

        # Tách số liệu ngày mới / ngày trước theo metric_key.
        nay = {}
        truoc = {}
        for r in rows_dm:
            if r["ngay"] == ngay_moi:
                nay[r["metric_key"]] = r
            else:
                truoc[r["metric_key"]] = r

        # Dựng từng card Polaris.
        for key in _CARDS_POLARIS:
            if key not in nay:
                continue                  # metric này mart chưa có → bỏ qua

            nay_r = nay[key]
            gia_tri = nay_r["value"] or 0
            unit = nay_r["unit"]

            # Trend: CHÊNH LỆCH TUYỆT ĐỐI so với hôm trước (không dùng %, vì ngày
            # mới nhất là ngày đang dở nên luôn thấp hơn — % đọc như sụt giảm).
            truoc_r = truoc.get(key)
            if truoc_r is not None and truoc_r["value"] is not None:
                delta = gia_tri - truoc_r["value"]
                if delta >= 0:
                    mui_ten = "▲"
                else:
                    mui_ten = "▼"
                if unit:
                    don_vi = f" {unit}"
                else:
                    don_vi = ""
                trend = f"{mui_ten} {abs(delta):.0f}{don_vi} so với hôm trước · ngày {dmy(ngay_moi)}"
            else:
                trend = f"ngày {dmy(ngay_moi)}"

            card = {}
            card["label"] = nay_r["label"]
            card["value"] = round(gia_tri)
            card["trend"] = trend
            card["status"] = _status(key, gia_tri)
            # Chỉ card có đơn vị mới gắn khoá 'unit' (giữ đúng shape bản cũ).
            if unit:
                card["unit"] = unit
            card_polaris[key] = card

    # ══ Ghép 4 card theo đúng thứ tự hiển thị (bỏ card nào nguồn trống) ═══════
    thu_tu = [
        card_luot_kham,                    # 1. Tổng lượt khám    (iceberg)
        card_polaris.get("cho_kham_tb"),   # 2. Chờ khám TB       (polaris)
        card_benh_nhan,                    # 3. Tổng số bệnh nhân (iceberg) — thay "Chờ max"
        card_polaris.get("cap_cuu"),       # 4. Ca cấp cứu        (polaris)
    ]
    cards = []
    for c in thu_tu:
        if c is not None:
            cards.append(c)

    # Cả 2 nguồn đều lỗi/trống → mock cũ để demo không chết.
    if not cards:
        return data.KPIS
    return cards


@router.get("/visits-by-department")
def visits_by_department(
    dept: str | None = Query(None, description="Lọc theo tên khoa (khớp một phần, không phân biệt hoa thường)"),
    ngay: str | None = Query(None, description="Ngày YYYY-MM-DD; bỏ trống = ngày mới nhất"),
    limit: int = Query(50, ge=1, le=500),
):
    """Lượt khám theo khoa.

    `so_chi_dinh` bản cũ là SỐ CHỈ ĐỊNH DỊCH VỤ lấy từ mart viện phí của partner;
    ở đây nguồn là LƯỢT KHÁM. Hai đại lượng khác nhau, giữ tên cũ chỉ để frontend
    không phải sửa — đọc số thì hiểu là lượt khám.

    doanh_thu / phan_bhyt: `hdos_dm` không có dữ liệu viện phí → null.
    """
    where = _ngay_filter("visits_by_department", ngay)
    if dept:
        where += f" AND lower(ten_phong_ban) LIKE lower('%{gold.safe_str(dept)}%')"
    return query_or(
        f"SELECT ten_phong_ban        AS departmentname, "
        f"       luot_kham            AS so_chi_dinh, "
        f"       CAST(NULL AS double) AS doanh_thu, "
        f"       CAST(NULL AS double) AS phan_bhyt, "
        f"       ngay, ma_phong_ban, "
        f"       CAST(cho_tb_phut AS integer) AS cho_tb_phut, cap_cuu "
        f"FROM {DM}.visits_by_department {where} "
        f"ORDER BY luot_kham DESC LIMIT {gold.safe_limit(limit, 50)}", [])


@router.get("/clinic-rooms")
def clinic_rooms(ngay: str | None = Query(None, description="Ngày YYYY-MM-DD; bỏ trống = ngày mới nhất")):
    """Tải theo phòng khám — shape cũ: room / wait_minutes / waiting_patients / status.

    `clinic_rooms` chỉ là danh mục (27 phòng, không có số đo) nên phải LEFT JOIN
    sang `visits_by_department` mới ra tải thực tế. LEFT JOIN để phòng không phát
    sinh lượt khám nào vẫn hiện với 0 thay vì biến mất — phòng vắng cũng là tin.

    `waiting_patients` bản cũ là số BN ĐANG ĐỢI tại thời điểm xem; mart chốt theo
    ngày nên ở đây là TỔNG LƯỢT KHÁM cả ngày của phòng đó.
    """
    ngay_sql = (f"DATE '{gold.safe_date(ngay, 'ngay')}'" if ngay
                else _ngay_moi_nhat("visits_by_department"))
    rows = query_or(
        f"SELECT r.ten_phong_ban AS room, "
        f"       CAST(v.cho_tb_phut AS integer) AS wait_minutes, "
        f"       coalesce(v.luot_kham, 0)       AS waiting_patients, "
        f"       r.ma_phong_ban, r.loai_phong_ban, r.so_giuong, "
        f"       coalesce(v.cap_cuu, 0)         AS cap_cuu "
        f"FROM {DM}.clinic_rooms r "
        f"LEFT JOIN {DM}.visits_by_department v "
        f"       ON v.ma_phong_ban = r.ma_phong_ban AND v.ngay = {ngay_sql} "
        f"ORDER BY coalesce(v.luot_kham, 0) DESC", None)
    if rows is None:
        return data.CLINIC_ROOMS

    # status: giữ đúng 3 giá trị bản cũ (normal/warn/over) để frontend tô màu.
    for r in rows:
        cho = r["wait_minutes"]
        r["status"] = "normal" if not cho else "over" if cho > 30 else "warn" if cho > 15 else "normal"
    return rows


@router.get("/emergency-cases")
def emergency_cases(
    triage: str | None = Query(None, deprecated=True,
                               description="KHÔNG CÒN TÁC DỤNG — HIS Việt Nam không phân loại P1/P2/P3"),
    ngay: str | None = Query(None, description="Ngày YYYY-MM-DD; bỏ trống = ngày mới nhất"),
    limit: int = Query(50, ge=1, le=500),
):
    """Ca cấp cứu trong ngày — shape cũ: id / patient / doctor / waiting / status.

    `triage` luôn null: HIS Việt Nam không phân loại mức độ ưu tiên, partner đã
    xác nhận và frontend gỡ card Triage. Vẫn trả khoá này để FE cũ không KeyError,
    và tham số lọc giữ lại (không tác dụng) để URL cũ không gãy thành 422.

    `waiting` là TỔNG THỜI GIAN XỬ LÝ (đăng ký → hoàn thành), không phải thời
    gian chờ: mart `emergency_cases` không có `time_bat_dau_kham` nên không tính
    được mốc bắt đầu khám. Ca chưa xong thì null.
    """
    return query_or(
        f"SELECT so_kham_benh_id AS id, "
        f"       ten_benh_nhan   AS patient, "
        f"       ten_bac_si      AS doctor, "
        f"       CAST(NULL AS varchar) AS triage, "
        f"       CASE WHEN time_hoan_thanh IS NULL THEN NULL "
        f"            ELSE CAST(date_diff('minute', "
        f"                 from_iso8601_timestamp(time_dang_ky_kham), "
        f"                 from_iso8601_timestamp(time_hoan_thanh)) AS varchar) || ' phút' "
        f"       END AS waiting, "
        f"       CASE WHEN time_hoan_thanh IS NULL THEN 'Đang xử lý' "
        f"            ELSE 'Đã hoàn thành' END AS status, "
        f"       ngay, ma_benh_nhan, ma_nhan_vien, ma_phong_ban, ten_phong_ban, "
        f"       time_dang_ky_kham, time_hoan_thanh "
        f"FROM {DM}.emergency_cases {_ngay_filter('emergency_cases', ngay)} "
        f"ORDER BY time_dang_ky_kham DESC LIMIT {gold.safe_limit(limit, 50)}", [])


@router.get("/patient-flow")
def patient_flow(ngay: str | None = Query(None, description="Ngày YYYY-MM-DD; bỏ trống = ngày mới nhất")):
    """Dòng chảy bệnh nhân — shape cũ: {stages: [{stage, count, state}], avg_tat_minutes}.

    Bản cũ có 7 bước (Đăng ký → Chờ khám → ... → Hoàn thành) nhưng đó là mock.
    Mart chỉ chốt 3 trạng thái khám thật, nên trả 3 bước — ít bước hơn nhưng là
    số thật. `avg_tat_minutes` không có nguồn trong mart → null.
    """
    rows = query_or(
        f"SELECT ngay, trang_thai_kham_id, trang_thai_kham_desc AS stage, "
        f"       so_luong AS count "
        f"FROM {DM}.flow_daily {_ngay_filter('flow_daily', ngay)} "
        f"ORDER BY trang_thai_kham_id", None)
    if not rows:
        return {"stages": data.PATIENT_FLOW, "avg_tat_minutes": 23}

    # state: 3 giá trị bản cũ dùng để tô màu bước.
    _STATE = {1: "warn", 2: "pending", 3: "done"}
    return {
        "ngay": rows[0]["ngay"],
        "tong": sum(r["count"] for r in rows),
        "avg_tat_minutes": None,
        "stages": [{"stage": r["stage"], "count": r["count"],
                    "state": _STATE.get(r["trang_thai_kham_id"], "pending")} for r in rows],
    }


@router.get("/flow-daily")
def flow_daily(
    from_date: str | None = Query(None, alias="from", description="Từ ngày (YYYY-MM-DD)"),
    to_date: str | None = Query(None, alias="to", description="Đến ngày (YYYY-MM-DD)"),
    limit: int = Query(30, ge=1, le=500),
    order: str = Query("desc", pattern="^(asc|desc)$", description="Thứ tự theo ngày"),
):
    """Lượt khám theo ngày — shape cũ: date_key / year / month / so_luot_kham / so_benh_nhan.

    Kèm thêm 3 cột tách theo trạng thái (dang_cho / dang_kham / da_kham) để vẽ
    stacked chart; frontend cũ bỏ qua được.

    `so_benh_nhan` (bệnh nhân duy nhất) mart không đếm → null. Vẽ line chart thì
    dùng order=asc.
    """
    conds = []
    if f := gold.safe_date(from_date, "from"):
        conds.append(f"ngay >= DATE '{f}'")
    if t := gold.safe_date(to_date, "to"):
        conds.append(f"ngay <= DATE '{t}'")
    where = f"WHERE {' AND '.join(conds)} " if conds else ""

    return query_or(
        f"SELECT ngay AS date_key, "
        f"       year(ngay)  AS year, "
        f"       month(ngay) AS month, "
        f"       sum(so_luong) AS so_luot_kham, "
        f"       CAST(NULL AS bigint) AS so_benh_nhan, "
        f"       sum(if(trang_thai_kham_id = 1, so_luong, 0)) AS dang_cho, "
        f"       sum(if(trang_thai_kham_id = 2, so_luong, 0)) AS dang_kham, "
        f"       sum(if(trang_thai_kham_id = 3, so_luong, 0)) AS da_kham "
        f"FROM {DM}.flow_daily {where}"
        f"GROUP BY ngay ORDER BY ngay {order.upper()} "
        f"LIMIT {gold.safe_limit(limit)}", [])


# ── Đọc THẲNG từ silver luồng ingest (iceberg.hdos_silver) ────────────────────
#
# Khác nhóm endpoint trên (đọc mart Polaris đã tổng hợp): nhóm /silver/* tính KPI
# trực tiếp từ fact_kham_chua_benh vừa ingest, chứng minh dữ liệu bắn qua API là
# query được ngay end-to-end. Cùng shape trả về nên frontend M01 dùng lại được.


@router.get("/silver/kpis")
def silver_kpis(ngay: str | None = Query(None, description="Ngày YYYY-MM-DD; bỏ trống = ngày mới nhất")):
    """4 KPI của ngày mới nhất, tính thẳng từ iceberg.hdos_silver.fact_kham_chua_benh."""
    where = (f"WHERE date(time_dang_ky_kham) = DATE '{gold.safe_date(ngay, 'ngay')}'"
             if ngay else f"WHERE date(time_dang_ky_kham) = {_NGAY_MOI_SILVER}")
    rows = query_or(
        f"SELECT max(date(time_dang_ky_kham))      AS ngay, "
        f"       count(*)                          AS tong_luot_kham, "
        f"       round(avg({_CHO_PHUT}))           AS cho_kham_tb, "
        f"       max({_CHO_PHUT})                  AS cho_max, "
        f"       count_if(is_ca_cap_cuu)           AS cap_cuu "
        f"FROM {SILVER}.fact_kham_chua_benh {where}", None)
    if not rows or rows[0]["tong_luot_kham"] in (None, 0):
        return data.KPIS                          # silver trống / Trino lỗi → mock cũ

    r = rows[0]
    ngay_moi = r["ngay"]

    def card(label, key, value, unit=None):
        c = {"label": label, "value": round(value or 0),
             "trend": f"ngày {dmy(ngay_moi)}", "status": _status(key, value or 0)}
        if unit:
            c["unit"] = unit
        return c

    return [
        card("Tổng lượt khám", "tong_luot_kham", r["tong_luot_kham"]),
        card("Chờ khám TB", "cho_kham_tb", r["cho_kham_tb"], "phút"),
        card("Chờ max", "cho_max", r["cho_max"], "phút"),
        card("Ca cấp cứu", "cap_cuu", r["cap_cuu"]),
    ]


@router.get("/silver/visits-by-department")
def silver_visits_by_department(
    ngay: str | None = Query(None, description="Ngày YYYY-MM-DD; bỏ trống = ngày mới nhất"),
    limit: int = Query(50, ge=1, le=500),
):
    """Lượt khám theo khoa — join fact silver × dim_phong_ban silver."""
    ngay_sql = (f"DATE '{gold.safe_date(ngay, 'ngay')}'" if ngay else _NGAY_MOI_SILVER)
    return query_or(
        f"SELECT p.ten_phong_ban              AS departmentname, "
        f"       count(*)                     AS so_chi_dinh, "
        f"       p.ma_phong_ban, "
        f"       CAST(round(avg({_CHO_PHUT})) AS integer) AS cho_tb_phut, "
        f"       count_if(f.is_ca_cap_cuu)    AS cap_cuu, "
        f"       date(f.time_dang_ky_kham)    AS ngay "
        f"FROM {SILVER}.fact_kham_chua_benh f "
        f"JOIN {SILVER}.dim_phong_ban p ON p.ma_phong_ban = f.ma_phong_ban "
        f"WHERE date(f.time_dang_ky_kham) = {ngay_sql} "
        f"GROUP BY p.ten_phong_ban, p.ma_phong_ban, date(f.time_dang_ky_kham) "
        f"ORDER BY count(*) DESC LIMIT {gold.safe_limit(limit, 50)}", [])


@router.get("/silver/flow-daily")
def silver_flow_daily(
    limit: int = Query(30, ge=1, le=500),
    order: str = Query("desc", pattern="^(asc|desc)$", description="Thứ tự theo ngày"),
):
    """Lượt khám theo ngày (tách theo trạng thái khám) — thẳng từ fact silver."""
    return query_or(
        f"SELECT date(time_dang_ky_kham)              AS date_key, "
        f"       count(*)                             AS so_luot_kham, "
        f"       count_if(trang_thai_kham_id = 1)     AS dang_cho, "
        f"       count_if(trang_thai_kham_id = 2)     AS dang_kham, "
        f"       count_if(trang_thai_kham_id = 3)     AS da_kham "
        f"FROM {SILVER}.fact_kham_chua_benh "
        f"GROUP BY date(time_dang_ky_kham) "
        f"ORDER BY 1 {order.upper()} LIMIT {gold.safe_limit(limit)}", [])


@router.get("/forecast")
def forecast():
    """Dự báo lượt khám 4 giờ tới — CÒN LÀ MOCK.

    Mart chốt theo ngày, không giữ phân bố theo giờ nên không tính được. Muốn làm
    thật thì tầng mart phải thêm bảng theo giờ, lấy từ `hour(time_dang_ky_kham)`
    của fact_kham_chua_benh — dữ liệu đã có sẵn, chỉ thiếu bảng tổng hợp.
    """
    return {"hourly": data.FORECAST, "peak_hour": "13:00", "is_mock": True}
