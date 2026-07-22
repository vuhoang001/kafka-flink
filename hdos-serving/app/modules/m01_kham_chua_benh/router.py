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

import os
from datetime import date, timedelta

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

# Data mart tầng SILVER của partner trên Polaris — catalog `polaris_silver`,
# namespace `hdos_dm` (dim_benh_nhan, fact_kham_chua_benh, dim_trang_thai_kham...).
# KHÁC hẳn `SILVER` ở trên (silver luồng ingest của ta, catalog local `iceberg`).
# Nguồn cho endpoint /patients-in-exam. Đổi env này quay về catalog khác mà không sửa code.
#
# TẠM: cắm mặc định vào iceberg.hdos_silver (= SILVER) để chạy trên dữ liệu ingest
# mới nhất thay vì mart partner. Muốn quay lại mart: đặt env
# HDOS_SILVER_DM_SCHEMA=polaris_silver.hdos_dm và HDOS_SILVER_DM_TIME_VARCHAR=1.
SILVER_DM = os.environ.get("HDOS_SILVER_DM_SCHEMA", SILVER)

# Cột time_* của SILVER_DM là kiểu gì?
#   - Mart partner (polaris_silver.hdos_dm): VARCHAR ISO8601 ("2026-07-20T09:17:04")
#     → date(varchar) lỗi cast, phải from_iso8601_timestamp / substr trước.
#   - iceberg.hdos_silver (silver luồng ingest): timestamp THẬT → dùng thẳng.
# TẠM: mặc định "0" (timestamp) khớp với SILVER_DM đang cắm vào iceberg.hdos_silver.
_DM_TIME_VARCHAR = os.environ.get("HDOS_SILVER_DM_TIME_VARCHAR", "0") == "1"


def _dm_ts(col: str) -> str:
    """Biểu thức timestamp từ một cột time_* của SILVER_DM (theo kiểu cột)."""
    return f"from_iso8601_timestamp({col})" if _DM_TIME_VARCHAR else col


# 3 trạng thái khám trong dim_trang_thai_kham: 1 Đang chờ · 2 Đang khám · 3 Đã khám.
_TRANG_THAI_KHAM = {1: "Đang chờ", 2: "Đang khám", 3: "Đã khám"}

# Chờ khám (phút) = time_bat_dau_kham − time_dang_ky_kham; null khi chưa gọi vào khám.
_CHO_PHUT = "date_diff('minute', time_dang_ky_kham, time_bat_dau_kham)"
# Ngày nghiệp vụ = ngày đăng ký khám; "hôm nay" = ngày mới nhất có trong fact.
_NGAY_MOI_SILVER = (
    f"(SELECT max(date(time_dang_ky_kham)) FROM {SILVER}.fact_kham_chua_benh)"
)


# Ngày đăng ký khám (DATE) từ SILVER_DM. VARCHAR → from_iso8601_timestamp rồi date()
# (đúng ngày thực tế theo timezone; substr 10 ký tự lấy nhầm ngày UTC gốc);
# timestamp → date() thẳng. `col` cho phép prefix "f." khi join. Dùng chung _dm_ts().
def _ngay_dk_dm(col: str = "time_dang_ky_kham") -> str:
    return f"date({_dm_ts(col)})"


# Thời gian chờ (phút) trên SILVER_DM. Lượt CHƯA vào khám (time_bat_dau_kham NULL)
# → chờ tính tới current_timestamp (vẫn đang đợi). `alias` cho prefix bảng ("f.").
def _cho_phut_dm(alias: str = "") -> str:
    p = f"{alias}." if alias else ""
    return (
        f"date_diff('minute', {_dm_ts(f'{p}time_dang_ky_kham')}, "
        f"COALESCE({_dm_ts(f'{p}time_bat_dau_kham')}, current_timestamp))"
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
# 4 card của /kpis, MỖI CARD MỘT CÂU TRUY VẤN RIÊNG (xem hàm kpis) — không gộp,
# không loop. Cả 4 nay tính thẳng từ iceberg.hdos_silver, phạm vi HÔM NAY
# (time_dang_ky_kham = current_date):
#   "Tổng lượt khám"     ← fact: count(*)
#   "Chờ khám TB"        ← fact: sum(chờ) / count(*)
#   "Tổng số bệnh nhân"  ← dim_benh_nhan: count(*) (toàn hệ thống, không lọc ngày)
#   "Chờ tối đa"         ← fact: max(chờ)
# chờ = time_bat_dau_kham − time_dang_ky_kham (phút).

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
    """4 KPI HÔM NAY (current_date). Tất cả đọc từ SILVER (iceberg.hdos_silver —
    silver luồng ingest, nơi simulator/API ingest ghi vào):

      1. "Tổng lượt khám"    ← count lượt đăng ký khám hôm nay
      2. "Chờ khám TB"       ← sum(chờ)/count lượt hôm nay
      3. "Tổng số bệnh nhân" ← count dim_benh_nhan (toàn hệ thống, không lọc ngày)
      4. "Chờ tối đa"        ← max(chờ) của lượt Đang chờ hôm nay (tới hiện tại)

    time_* ở iceberg là timestamp THẬT → date()/date_diff() thẳng, KHÔNG
    from_iso8601_timestamp. Nhờ đọc iceberg nên simulator ingest tới đâu card cập
    nhật tới đó. Không gộp query, không loop.
    """
    cards = []

    # ══ 1. Tổng lượt khám — đếm lượt ĐĂNG KÝ KHÁM HÔM NAY (current_date) ═══════
    # Đọc iceberg.hdos_silver (time_* là timestamp → date() thẳng).
    rows = query_or(
        f"SELECT count(*) AS tong_luot_kham "
        f"FROM {SILVER}.fact_kham_chua_benh "
        f"WHERE date(time_dang_ky_kham) = current_date",
        None)
    if rows:
        gia_tri = rows[0]["tong_luot_kham"] or 0
        card = {}
        card["label"] = "Tổng lượt khám"
        card["value"] = round(gia_tri)
        card["trend"] = "hôm nay"
        card["status"] = _status("tong_luot_kham", gia_tri)
        cards.append(card)



    # ══ 2. Chờ khám TB — iceberg: TỔNG thời gian chờ / TỔNG lượt khám ══════════
    # Chờ = time_bat_dau_kham − time_dang_ky_kham (phút). Lượt chưa vào khám thì
    # date_diff = NULL, sum bỏ qua; MẪU SỐ là count(*) = tổng lượt khám. Cùng
    # nguồn/ngày như card 1: SILVER (iceberg) + current_date.
    rows = query_or(
        f"SELECT sum(date_diff('minute', time_dang_ky_kham, time_bat_dau_kham)) AS tong_cho, "
        f"       count(*) AS tong_luot "
        f"FROM {SILVER}.fact_kham_chua_benh "
        f"WHERE date(time_dang_ky_kham) = current_date",
        None)
    # Luôn hiện card (0 phút khi hôm nay chưa có lượt nào) — không ẩn.
    if rows:
        tong_luot = rows[0]["tong_luot"] or 0
        tong_cho = rows[0]["tong_cho"] or 0
        cho_tb = tong_cho / tong_luot if tong_luot else 0
        card = {}
        card["label"] = "Chờ khám TB"
        card["value"] = round(cho_tb)
        card["trend"] = "hôm nay"
        card["status"] = _status("cho_kham_tb", cho_tb)
        card["unit"] = "phút"
        cards.append(card)

    # ══ 3. Tổng số bệnh nhân — đếm dim_benh_nhan iceberg ══════════════════════
    # count(*) = số bệnh nhân duy nhất. "Toàn hệ thống" nên KHÔNG lọc ngày; cùng
    # nguồn SILVER (iceberg) như các card kia.
    # rows = query_or(
    #     f"SELECT count(*) AS tong_benh_nhan FROM {SILVER}.dim_benh_nhan", None)
    # if rows and rows[0]["tong_benh_nhan"]:
    #     gia_tri = rows[0]["tong_benh_nhan"]
    #     card = {}
    #     card["label"] = "Tổng số bệnh nhân"
    #     card["value"] = round(gia_tri)
    #     card["trend"] = "toàn hệ thống"
    #     card["status"] = _status("tong_benh_nhan", gia_tri)
    #     cards.append(card)

    rows = query_or(
        f"SELECT count(*) AS tong_luot_kham "
        f"FROM {SILVER}.fact_kham_chua_benh "
        f"WHERE date(time_dang_ky_kham) = current_date and is_ca_cap_cuu = true",
        None)
    if rows:
        gia_tri = rows[0]["tong_luot_kham"] or 0
        card = {}
        card["label"] = "Tổng số ca cấp cứu trong ngày"
        card["value"] = round(gia_tri)
        card["trend"] = "hôm nay"
        card["status"] = _status("tong_luot_kham", gia_tri)
        cards.append(card)

    # ══ 4. Chờ tối đa — người ĐANG CHỜ lâu nhất tại thời điểm này ═════════════
    # KHỚP ĐỊNH NGHĨA với drawer /max-waiting-by-day: chỉ lượt Đang chờ
    # (trang_thai_kham_id = 1), chờ tính tới HIỆN TẠI (chưa vào khám nên
    # time_bat_dau_kham NULL → COALESCE current_timestamp). Cùng nguồn/ngày như
    # card 1: SILVER (iceberg) + current_date.
    rows = query_or(
        f"SELECT max(date_diff('minute', time_dang_ky_kham, "
        f"           COALESCE(time_bat_dau_kham, current_timestamp))) AS cho_max "
        f"FROM {SILVER}.fact_kham_chua_benh "
        f"WHERE trang_thai_kham_id = 1 AND date(time_dang_ky_kham) = current_date",
        None)
    # Luôn hiện card (0 phút khi hôm nay không có ai đang chờ) — không ẩn.
    if rows:
        cho_max = rows[0]["cho_max"] or 0
        card = {}
        card["label"] = "Chờ tối đa"
        card["value"] = round(cho_max)
        card["trend"] = "hôm nay"
        card["status"] = _status("cho_max", cho_max)
        card["unit"] = "phút"
        cards.append(card)

    # Cả 4 nguồn đều lỗi/trống → mock cũ để demo không chết.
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


# Mart SILVER của partner trên Polaris. Cột time_* là VARCHAR ISO-8601 → phải
# from_iso8601_timestamp trước khi date_diff (KHÁC SILVER_DM đang trỏ
# iceberg.hdos_silver dùng timestamp thật). Card /clinic-rooms đọc CỐ ĐỊNH nguồn
# này theo yêu cầu; đổi schema qua env mà không sửa code.
POLARIS_SILVER = os.environ.get("HDOS_POLARIS_SILVER_SCHEMA", "polaris_silver.hdos_dm")


@router.get("/clinic-rooms")
def clinic_rooms(ngay: str | None = Query(
        None, description="Ngày đăng ký khám YYYY-MM-DD; bỏ trống = toàn bộ")):
    """Tải theo phòng khám — GOM THEO PHÒNG BAN từ polaris_silver.hdos_dm.

    Shape giữ nguyên bản cũ (room / wait_minutes / waiting_patients / status) nên
    frontend không phải sửa. Mỗi dòng = MỘT phòng ban (GROUP BY → không còn lặp
    như bản join sang mart clinic_rooms × visits_by_department). Số đo tính thẳng
    từ fact:

      - wait_minutes     = chờ khám TB (phút) = sum(bắt đầu − đăng ký) / tổng lượt.
                           NULL khi cả phòng chưa có lượt nào vào khám (FE hiện "—").
      - waiting_patients = số bệnh nhân của phòng = count(distinct benh_nhan_ma).

    Nguồn: POLARIS_SILVER (polaris_silver.hdos_dm — mart partner). Cột time_* là
    VARCHAR ISO nên bọc from_iso8601_timestamp(nullif(col,'')) trước date_diff
    (nullif để chuỗi rỗng không làm hàm parse ném lỗi cả câu). Bỏ trống `ngay` =
    tính trên TOÀN BỘ dữ liệu; truyền ngay=YYYY-MM-DD để lọc theo ngày đăng ký khám.

    INNER JOIN dim_phong_ban: lượt có ma_phong_ban không khớp danh mục thì không
    quy được về phòng nào nên bỏ (và giữ `room` luôn khác null cho FE).
    """
    ts_dk = "from_iso8601_timestamp(nullif(f.time_dang_ky_kham, ''))"
    ts_bd = "from_iso8601_timestamp(nullif(f.time_bat_dau_kham, ''))"

    where = ""
    if ngay:
        d = gold.safe_date(ngay, "ngay")
        where = f"WHERE date({ts_dk}) = DATE '{d}' "

    cho_phut = f"date_diff('minute', {ts_dk}, {ts_bd})"

    rows = query_or(
        f"SELECT pb.ten_phong_ban AS room, "
        f"       CAST(round(1.0 * sum({cho_phut}) / count(*)) AS integer) AS wait_minutes, "
        f"       count(DISTINCT f.benh_nhan_ma) AS waiting_patients "
        f"FROM {POLARIS_SILVER}.fact_kham_chua_benh f "
        f"JOIN {POLARIS_SILVER}.dim_phong_ban pb ON pb.ma_phong_ban = f.ma_phong_ban "
        f"{where}"
        f"GROUP BY pb.ma_phong_ban, pb.ten_phong_ban "
        f"ORDER BY count(*) DESC", None)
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


@router.get("/patients-in-exam")
def patients_in_exam(
    page: int = Query(1, ge=1, description="Trang hiện tại (1-based)"),
    page_size: int = Query(20, ge=1, le=100, description="Số dòng mỗi trang"),
    trang_thai: int | None = Query(
        None, ge=1, le=3,
        description="Lọc trạng thái khám: 1 Đang chờ · 2 Đang khám · 3 Đã khám. "
                    "Bỏ trống = tất cả lượt có trạng thái."),
    q: str | None = Query(
        None, description="Tìm theo tên hoặc mã bệnh nhân (khớp một phần, không phân biệt hoa thường)"),
    ngay: str | None = Query(
        None, description="Lọc theo ngày đăng ký khám (YYYY-MM-DD). Bỏ trống = ngày hôm nay."),
):
    """Danh sách lượt khám (bệnh nhân đang trong quy trình khám) — CÓ PHÂN TRANG.

    Nguồn: `polaris_silver.hdos_dm` (dim_benh_nhan × fact_kham_chua_benh ×
    dim_trang_thai_kham). Đây là dữ liệu để mở rộng card "Tổng lượt khám" ở trang
    /clinical: bấm mũi tên → xem chi tiết từng bệnh nhân + trạng thái.

    Mỗi dòng = MỘT LƯỢT KHÁM (một bệnh nhân có nhiều lượt → nhiều dòng), khoá duy
    nhất là `so_kham_benh_id`. Mặc định lọc theo NGÀY MỚI NHẤT có trong fact (data
    batch/mock không nằm đúng current_date); truyền `ngay=YYYY-MM-DD` để xem ngày
    khác. Trả mọi lượt có
    trạng thái (`trang_thai_kham_id IS NOT NULL`); `trang_thai=2` lọc "đang khám".
    Tên phòng ban (`ten_phong_ban`) lấy từ dim_phong_ban thay cho mã phòng ban.

    Trả về shape phân trang chuẩn:
        {items, page, page_size, total, total_pages}

    ORDER BY ma_benh_nhan, so_kham_benh_id — khoá ổn định để OFFSET/LIMIT không
    nhảy dòng giữa các trang.
    """
    # WHERE: luôn có "IS NOT NULL" (bỏ dòng dim không khớp lượt nào), cộng dồn
    # filter ngày + trạng thái + tìm kiếm. Mọi input đã qua safe_* / ép kiểu int.
    # Ngày đăng ký khám: có tham số thì dùng, bỏ trống = HÔM NAY (current_date) —
    # giống /waiting-patients. FE tự đặt DatePicker mặc định hôm nay khi ngay = None.
    if ngay:
        ngay_resolved = gold.safe_date(ngay, "ngay")
        ngay_sql = f"DATE '{ngay_resolved}'"
    else:
        ngay_resolved = None   # FE tự đặt DatePicker mặc định hôm nay
        ngay_sql = "current_date"
    conds = [
        "f.trang_thai_kham_id IS NOT NULL",
        f"{_ngay_dk_dm('f.time_dang_ky_kham')} = {ngay_sql}",
    ]
    if trang_thai is not None:
        conds.append(f"f.trang_thai_kham_id = {int(trang_thai)}")
    if q:
        kw = gold.safe_str(q)
        conds.append(
            f"(lower(bn.ten_benh_nhan) LIKE lower('%{kw}%') "
            f"OR lower(bn.ma_benh_nhan) LIKE lower('%{kw}%'))")
    where = "WHERE " + " AND ".join(conds)

    frm = (
        f"FROM {SILVER_DM}.dim_benh_nhan bn "
        f"LEFT JOIN {SILVER_DM}.fact_kham_chua_benh f "
        f"       ON bn.ma_benh_nhan = f.benh_nhan_ma "
        f"LEFT JOIN {SILVER_DM}.dim_trang_thai_kham tt "
        f"       ON tt.trang_thai_kham_id = f.trang_thai_kham_id "
        f"LEFT JOIN {SILVER_DM}.dim_phong_ban pb "
        f"       ON pb.ma_phong_ban = f.ma_phong_ban ")

    # Tổng số dòng khớp filter (cho phân trang). Trino lỗi/trống → 0, không crash.
    total_rows = query_or(f"SELECT count(*) AS total {frm}{where}", None)
    total = int(total_rows[0]["total"]) if total_rows and total_rows[0]["total"] else 0

    offset = (page - 1) * page_size
    items = query_or(
        f"SELECT f.so_kham_benh_id, "
        f"       bn.ma_benh_nhan, bn.ten_benh_nhan, "
        f"       f.trang_thai_kham_id, tt.trang_thai_kham_desc, "
        f"       pb.ten_phong_ban, f.time_dang_ky_kham, f.time_bat_dau_kham "
        f"{frm}{where} "
        f"ORDER BY bn.ma_benh_nhan, f.so_kham_benh_id "
        f"OFFSET {offset} LIMIT {page_size}", [])

    return {
        "items": items,
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": (total + page_size - 1) // page_size if total else 0,
        # Ngày thực sự đang lọc (đã resolve) để FE hiển thị đúng trên DatePicker.
        "ngay": ngay_resolved,
    }


@router.get("/emergency-visits")
def emergency_visits(
    page: int = Query(1, ge=1, description="Trang hiện tại (1-based)"),
    page_size: int = Query(20, ge=1, le=100, description="Số dòng mỗi trang"),
    trang_thai: int | None = Query(
        None, ge=1, le=3,
        description="Lọc trạng thái khám: 1 Đang chờ · 2 Đang khám · 3 Đã khám. "
                    "Bỏ trống = tất cả trạng thái."),
    ngay: str | None = Query(
        None, description="Lọc theo ngày đăng ký khám (YYYY-MM-DD). Bỏ trống = hôm nay."),
):
    """Danh sách CA CẤP CỨU trong ngày (is_ca_cap_cuu = true) — CÓ PHÂN TRANG.

    Drill-down cho card "Tổng số ca cấp cứu trong ngày" ở trang /clinical: bấm mũi
    tên → xem từng ca cấp cứu, lọc theo ngày đăng ký khám và theo trạng thái khám.

    Nguồn: `iceberg.hdos_silver` (fact_kham_chua_benh × dim_phong_ban ×
    dim_trang_thai_kham). Tên/mã bệnh nhân lấy THẲNG trên fact (benh_nhan_ten,
    benh_nhan_ma) nên KHÔNG cần join dim_benh_nhan. `so_phut_cho` = số phút từ đăng
    ký tới khi bắt đầu khám (NULL nếu chưa vào khám) — khớp câu SQL gốc
    `date_diff('minute', time_dang_ky_kham, time_bat_dau_kham)`.

    `is_ca_cap_cuu = true` là điều kiện CỐ ĐỊNH của card này. Mặc định lọc HÔM NAY
    (current_date) để khớp đúng con số trên KPI; truyền ngay=YYYY-MM-DD để xem ngày
    khác. Chỉ lấy lượt có trạng thái (`trang_thai_kham_id IS NOT NULL`).

    ORDER BY time_dang_ky_kham DESC, so_kham_benh_id — khoá ổn định cho OFFSET/LIMIT.
    """
    if ngay:
        ngay_resolved = gold.safe_date(ngay, "ngay")
        ngay_sql = f"DATE '{ngay_resolved}'"
    else:
        ngay_resolved = None   # FE tự đặt DatePicker mặc định hôm nay
        ngay_sql = "current_date"
    conds = [
        "f.is_ca_cap_cuu = true",
        "f.trang_thai_kham_id IS NOT NULL",
        f"{_ngay_dk_dm('f.time_dang_ky_kham')} = {ngay_sql}",
    ]
    if trang_thai is not None:
        conds.append(f"f.trang_thai_kham_id = {int(trang_thai)}")
    where = "WHERE " + " AND ".join(conds)

    frm = (
        f"FROM {SILVER_DM}.fact_kham_chua_benh f "
        f"LEFT JOIN {SILVER_DM}.dim_trang_thai_kham tt "
        f"       ON tt.trang_thai_kham_id = f.trang_thai_kham_id "
        f"LEFT JOIN {SILVER_DM}.dim_phong_ban pb "
        f"       ON pb.ma_phong_ban = f.ma_phong_ban ")

    # Tổng số dòng khớp filter (cho phân trang). Trino lỗi/trống → 0, không crash.
    total_rows = query_or(f"SELECT count(*) AS total {frm}{where}", None)
    total = int(total_rows[0]["total"]) if total_rows and total_rows[0]["total"] else 0

    # Số phút chờ = time_bat_dau_kham − time_dang_ky_kham; NULL nếu chưa vào khám.
    so_phut_cho = (
        f"date_diff('minute', {_dm_ts('f.time_dang_ky_kham')}, "
        f"{_dm_ts('f.time_bat_dau_kham')})")

    offset = (page - 1) * page_size
    # Alias benh_nhan_ma/ten -> ma_benh_nhan/ten_benh_nhan để KHỚP contract chung
    # với /patients-in-exam (FE dùng chung patientInExamResponseSchema).
    items = query_or(
        f"SELECT f.so_kham_benh_id, "
        f"       f.benh_nhan_ma AS ma_benh_nhan, f.benh_nhan_ten AS ten_benh_nhan, "
        f"       f.trang_thai_kham_id, tt.trang_thai_kham_desc, "
        f"       pb.ten_phong_ban, f.time_dang_ky_kham, f.time_bat_dau_kham, "
        f"       {so_phut_cho} AS so_phut_cho "
        f"{frm}{where} "
        f"ORDER BY f.time_dang_ky_kham DESC, f.so_kham_benh_id "
        f"OFFSET {offset} LIMIT {page_size}", [])

    return {
        "items": items,
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": (total + page_size - 1) // page_size if total else 0,
        # Ngày thực sự đang lọc (đã resolve) để FE hiển thị đúng trên DatePicker.
        "ngay": ngay_resolved,
    }


@router.get("/waiting-patients")
def waiting_patients(
    page: int = Query(1, ge=1, description="Trang hiện tại (1-based)"),
    page_size: int = Query(20, ge=1, le=100, description="Số dòng mỗi trang"),
    trang_thai: int = Query(
        1, ge=1, le=3,
        description="Trạng thái khám: 1 Đang chờ · 2 Đang khám · 3 Đã khám. "
                    "Mặc định 1 (Đang chờ) — endpoint này phục vụ hàng đợi CHỜ KHÁM."),
    q: str | None = Query(
        None, description="Tìm theo tên hoặc mã bệnh nhân (khớp một phần, không phân biệt hoa thường)"),
    ngay: str | None = Query(
        None, description="Lọc theo ngày đăng ký khám (YYYY-MM-DD). Bỏ trống = HÔM NAY."),
):
    """Hàng đợi CHỜ KHÁM — drill-down cho card "Chờ khám TB". CÓ PHÂN TRANG.

    Nguồn: `polaris_silver.hdos_dm` (dim_benh_nhan × fact_kham_chua_benh ×
    dim_trang_thai_kham × dim_phong_ban) — đúng câu truy vấn dựng card. Mỗi dòng =
    MỘT LƯỢT KHÁM kèm `so_phut_cho`:

        so_phut_cho = time_bat_dau_kham − time_dang_ky_kham (phút)

    Lượt CHƯA vào khám (time_bat_dau_kham NULL) thì chờ tính tới HIỆN TẠI
    (current_timestamp) — tức đang đợi tới giờ. Sắp xếp chờ lâu nhất lên đầu.

    Mặc định lọc theo NGÀY HÔM NAY (current_date) — cùng phạm vi với card "Chờ khám
    TB" ở /kpis (card cũng tính cho current_date). Truyền `ngay=YYYY-MM-DD` để xem
    ngày khác. Mặc định chỉ lấy lượt ĐANG CHỜ (`trang_thai=1`); truyền `trang_thai=2/3`
    để xem đang khám / đã khám.

    Trả về shape phân trang chuẩn: {items, page, page_size, total, total_pages, ngay}.

    ORDER BY so_phut_cho DESC NULLS LAST, ma_benh_nhan, so_kham_benh_id — khoá phụ
    ổn định để OFFSET/LIMIT không nhảy dòng khi thời gian chờ trùng nhau.
    """
    # Ngày mặc định = HÔM NAY (khác /patients-in-exam lấy ngày mới nhất): card
    # "Chờ khám TB" tính cho current_date nên drill-down bám đúng phạm vi đó.
    if ngay:
        ngay_resolved = gold.safe_date(ngay, "ngay")
        ngay_sql = f"DATE '{ngay_resolved}'"
    else:
        ngay_resolved = None   # FE tự đặt DatePicker mặc định hôm nay
        ngay_sql = "current_date"

    # trang_thai luôn có giá trị (mặc định 1 = Đang chờ); equality tự loại dòng
    # dim không khớp lượt nào (f.* NULL) nên không cần thêm IS NOT NULL.
    conds = [
        f"f.trang_thai_kham_id = {int(trang_thai)}",
        f"{_ngay_dk_dm('f.time_dang_ky_kham')} = {ngay_sql}",
    ]
    if q:
        kw = gold.safe_str(q)
        conds.append(
            f"(lower(bn.ten_benh_nhan) LIKE lower('%{kw}%') "
            f"OR lower(bn.ma_benh_nhan) LIKE lower('%{kw}%'))")
    where = "WHERE " + " AND ".join(conds)

    frm = (
        f"FROM {SILVER_DM}.dim_benh_nhan bn "
        f"LEFT JOIN {SILVER_DM}.fact_kham_chua_benh f "
        f"       ON bn.ma_benh_nhan = f.benh_nhan_ma "
        f"LEFT JOIN {SILVER_DM}.dim_trang_thai_kham tt "
        f"       ON tt.trang_thai_kham_id = f.trang_thai_kham_id "
        f"LEFT JOIN {SILVER_DM}.dim_phong_ban pb "
        f"       ON pb.ma_phong_ban = f.ma_phong_ban ")

    total_rows = query_or(f"SELECT count(*) AS total {frm}{where}", None)
    total = int(total_rows[0]["total"]) if total_rows and total_rows[0]["total"] else 0

    offset = (page - 1) * page_size
    items = query_or(
        f"SELECT f.so_kham_benh_id, "
        f"       bn.ma_benh_nhan, bn.ten_benh_nhan, "
        f"       f.trang_thai_kham_id, tt.trang_thai_kham_desc, "
        f"       pb.ten_phong_ban, f.time_dang_ky_kham, f.time_bat_dau_kham, "
        f"       {_cho_phut_dm('f')} AS so_phut_cho "
        f"{frm}{where} "
        f"ORDER BY so_phut_cho DESC NULLS LAST, bn.ma_benh_nhan, f.so_kham_benh_id "
        f"OFFSET {offset} LIMIT {page_size}", [])

    return {
        "items": items,
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": (total + page_size - 1) // page_size if total else 0,
        # Ngày đang lọc (null khi mặc định hôm nay — FE đã tự biết hôm nay).
        "ngay": ngay_resolved,
    }


def _default_last_n_days(days: int = 7) -> tuple[str | None, str | None]:
    r = query_or(
        f"SELECT max({_ngay_dk_dm()}) AS d "
        f"FROM {SILVER_DM}.fact_kham_chua_benh",
        None)
    if not r or not r[0]["d"]:
        return None, None
    latest = date.fromisoformat(r[0]["d"])
    return str(latest - timedelta(days=days - 1)), str(latest)


@router.get("/max-waiting-by-day")
def max_waiting_by_day(
    page: int = Query(1, ge=1, description="Trang hiện tại (1-based)"),
    page_size: int = Query(20, ge=1, le=100, description="Số dòng mỗi trang"),
    from_date: str | None = Query(None, alias="from", description="Từ ngày (YYYY-MM-DD)"),
    to_date: str | None = Query(None, alias="to", description="Đến ngày (YYYY-MM-DD)"),
):
    """Mỗi ngày lấy lượt khám có thời gian chờ dài nhất. Có phân trang và mặc định lấy 7 ngày gần nhất.

    Kết quả lấy từ `polaris_silver.hdos_dm` dựa trên `fact_kham_chua_benh` và các dim
    bảng bệnh nhân / trạng thái / phòng ban. Khi không có `from`/`to`, mặc định lọc
    7 ngày gần nhất trong nguồn dữ liệu.

    CHỈ tính lượt ĐANG CHỜ (`trang_thai_kham_id = 1`) — hàng đợi chưa vào khám.
    """
    if from_date:
        from_resolved = gold.safe_date(from_date, "from")
    else:
        from_resolved = None
    if to_date:
        to_resolved = gold.safe_date(to_date, "to")
    else:
        to_resolved = None

    if not from_resolved and not to_resolved:
        from_resolved, to_resolved = _default_last_n_days(7)

    # Lọc ngày dùng chung cho cả count và base. Cột time_dang_ky_kham chỉ có ở
    # fact nên không cần tiền tố alias — không nhập nhằng kể cả khi join dim.
    _ngay_dm = _ngay_dk_dm("time_dang_ky_kham")
    date_filters = []
    if from_resolved:
        date_filters.append(f"{_ngay_dm} >= DATE '{from_resolved}'")
    if to_resolved:
        date_filters.append(f"{_ngay_dm} <= DATE '{to_resolved}'")
    date_where = f" AND {' AND '.join(date_filters)}" if date_filters else ""

    total_rows = query_or(
        f"SELECT count(DISTINCT {_ngay_dm}) AS total "
        f"FROM {SILVER_DM}.fact_kham_chua_benh "
        f"WHERE trang_thai_kham_id = 1{date_where}",
        None)
    total = int(total_rows[0]["total"]) if total_rows and total_rows[0]["total"] else 0

    offset = (page - 1) * page_size
    items = query_or(
        f"WITH base AS ("
        f"    SELECT bn.ma_benh_nhan, bn.ten_benh_nhan, pb.ten_phong_ban, "
        f"           tt.trang_thai_kham_desc, "
        f"           {_ngay_dk_dm('f.time_dang_ky_kham')} AS ngay, "
        f"           {_cho_phut_dm('f')} AS so_phut_cho "
        f"    FROM {SILVER_DM}.dim_benh_nhan bn "
        f"    LEFT JOIN {SILVER_DM}.fact_kham_chua_benh f "
        f"           ON bn.ma_benh_nhan = f.benh_nhan_ma "
        f"    LEFT JOIN {SILVER_DM}.dim_trang_thai_kham tt "
        f"           ON tt.trang_thai_kham_id = f.trang_thai_kham_id "
        f"    LEFT JOIN {SILVER_DM}.dim_phong_ban pb "
        f"           ON pb.ma_phong_ban = f.ma_phong_ban "
        f"    WHERE f.trang_thai_kham_id = 1{date_where} "
        f"), "
        f"ranked AS ("
        f"    SELECT *, ROW_NUMBER() OVER (PARTITION BY ngay ORDER BY so_phut_cho DESC) AS rn "
        f"    FROM base "
        f") "
        f"SELECT ma_benh_nhan, ten_benh_nhan, ten_phong_ban, trang_thai_kham_desc, ngay, so_phut_cho "
        f"FROM ranked WHERE rn = 1 "
        f"ORDER BY ngay ASC "
        f"OFFSET {offset} LIMIT {page_size}", [] )

    return {
        "items": items,
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": (total + page_size - 1) // page_size if total else 0,
        "from": from_resolved,
        "to": to_resolved,
    }


@router.get("/forecast")
def forecast():
    """Dự báo lượt khám 4 giờ tới — CÒN LÀ MOCK.

    Mart chốt theo ngày, không giữ phân bố theo giờ nên không tính được. Muốn làm
    thật thì tầng mart phải thêm bảng theo giờ, lấy từ `hour(time_dang_ky_kham)`
    của fact_kham_chua_benh — dữ liệu đã có sẵn, chỉ thiếu bảng tổng hợp.
    """
    return {"hourly": data.FORECAST, "peak_hour": "13:00", "is_mock": True}
