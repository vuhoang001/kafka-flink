"""Trino client — đọc gold marts/dim/fact (Iceberg) cho hdos-serving.

hdos-serving chạy cùng network `confluent` với Trino → host mặc định `trino:8080`.
Data đọc từ catalog `iceberg`, schema `hdos_gold` (bucket riêng hdos-warehouse).

Triết lý: KHÔNG để demo chết khi warehouse chưa sẵn. `query_or(sql, fallback)` gặp
lỗi (Trino tắt / bảng chưa build) → trả `fallback` (mock cũ) + log, app vẫn chạy.

CACHE TTL — vì sao đặt ở ĐÂY (thêm 31/07/2026).
`query()` là chokepoint DUY NHẤT của toàn bộ đường đọc: `query_or` gọi nó,
`core.database.TrinoDatabase` gọi nó, và 21 file gọi thẳng module này chứ không đi
qua `Database`. Cache ở tầng repository hay ở `TrinoDatabase` đều bỏ sót một nửa
app. Ở đây thì một chỗ sửa, cả 22 module hưởng.

Đo trên .60 TRƯỚC khi thêm — vì sao cần:

  * Dashboard poll 5 giây/lần, mỗi vòng 13 truy vấn Trino → server bận ~60% thời
    gian chỉ để phục vụ MỘT tab trình duyệt.
  * 8 request song song vào serving: 3.8–4.1s mỗi cái (chạy một mình 1.0s), trong
    khi CHÍNH 8 câu đó gửi thẳng vào Trino chỉ mất 0.22–0.32s. Trino không nghẽn —
    chỗ nghẽn là serving chạy lại y nguyên một câu SQL cho từng request.
  * Dữ liệu gold đứng ở 2026-06-04 (`max(date_key)` của `fact_bed_stay`), tức
    không đổi suốt gần 2 tháng. Hỏi lại mỗi 5 giây không đem về số mới nào.

CHỈ CACHE ĐƯỜNG ĐỌC, và cả module này chỉ có đường đọc: không câu nào đi qua
`query()` là INSERT/CREATE/UPDATE (đã soát). Luồng ingest ghi bằng PyIceberg/boto3,
không đụng Trino, nên cache không nằm giữa bất kỳ đường ghi nào.

TTL 60s là ĐÁNH ĐỔI CÓ CHỦ Ý với ingest: POST ingest xong thì màn hình có thể còn
thấy số cũ tối đa 60 giây. Chấp nhận được vì ingest chạy theo mẻ, không phải nhập
liệu tương tác. Cần đọc-ngay-sau-ghi (test hợp đồng, soi tay) thì đặt
`HDOS_QUERY_CACHE_TTL=0` để tắt hẳn, không phải sửa code.

CACHE HAI TẦNG — vì sao thêm Redis (03/08/2026).
Cache theo tiến trình ở trên nhân lên đúng bằng số worker. ĐO trên .60: gọi TUẦN TỰ
12 lần cùng một endpoint, SQL y hệt, trong cùng một TTL → vẫn chạy 9 câu Trino thay
vì 3, vì mỗi worker trong 4 worker phải tự hâm nóng bản của nó. Ba lần gọi đầu đều
0,95–1,02s, mãi tới lần thứ ba mới xuống 0,03s.

Nay thành hai tầng: L1 trong tiến trình (như cũ, nhanh nhất, không tốn mạng) và L2
trên Redis DÙNG CHUNG cho cả 4 worker. Worker nào chạy câu SQL trước thì ba worker
còn lại trượt L1 nhưng TRÚNG L2 — hệ số nhân 4 biến mất mà vẫn giữ nguyên độ trễ
của L1 cho đường nóng.

L2 LÀ TUỲ CHỌN, KHÔNG BẮT BUỘC. Không đặt `HDOS_REDIS_URL` thì file này chạy y hệt
bản cũ (chỉ L1). Redis chết giữa chừng cũng không làm sập gì: lỗi bị nuốt, L2 tạm
nghỉ `_REDIS_COOLDOWN` giây rồi thử lại, trong lúc đó app chạy bằng L1. Cùng một
triết lý với `query_or` — hạ tầng phụ trợ hỏng thì chậm đi, không được chết.

POOL KẾT NỐI (03/08/2026). Trước đây mỗi câu SQL mở một `trino.dbapi.connect()` rồi
đóng — tức là mỗi câu một lượt bắt tay TCP mới, trong khi các handler đồng bộ của
FastAPI chạy trên threadpool có luồng sống lâu. Nay giữ kết nối THEO LUỒNG
(`threading.local`) để dùng lại HTTP keep-alive. Kết nối hỏng thì mở lại đúng một
lần — xem `_execute`.
"""

import hashlib
import json
import os
import threading
import time
from contextlib import contextmanager
from datetime import date, datetime
from decimal import Decimal

import trino

TRINO_HOST = os.environ.get("TRINO_HOST", "trino")
TRINO_PORT = int(os.environ.get("TRINO_PORT", "8080"))
TRINO_USER = os.environ.get("TRINO_USER", "hdos")
# Gold đọc từ Polaris của partner (catalog `polaris`, namespace `hdos_dw`) — đây là
# catalog MẶC ĐỊNH của session, nên query gold viết tên bảng trơn là đủ.
# Catalog local `iceberg` (bronze + CDC) ĐÃ GỠ HẲN 27/07/2026 — đừng viết
# `iceberg.…` nữa, không còn gì để trỏ tới. Silver của ta nằm ở catalog riêng, ghi
# đủ tên theo HDOS_SILVER_SCHEMA (mặc định `hdos_silver.hdos_silver`).
CATALOG    = os.environ.get("TRINO_CATALOG", "polaris")
SCHEMA     = os.environ.get("HDOS_GOLD_SCHEMA", "hdos_dw")
# Múi giờ session Trino. BẮT BUỘC = giờ VN: các cột time_* của silver là timestamp
# KHÔNG kèm zone, mang giá trị GIỜ ĐỊA PHƯƠNG (vd 19:36). Nếu session để mặc định UTC
# thì current_timestamp/current_date lệch −7h → date_diff(dang_ky, now) ra ÂM và
# `date(dang_ky)=current_date` sai ngày quanh nửa đêm. Đặt +07 để now khớp dữ liệu.
TRINO_TIMEZONE = os.environ.get("TRINO_TIMEZONE", "Asia/Ho_Chi_Minh")


def _jsonify(v):
    """Kiểu Trino → kiểu JSON-được: Decimal→float, date/datetime→ISO string."""
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, (date, datetime)):
        return v.isoformat()
    return v


# ── Cache kết quả truy vấn (TTL, theo TIẾN TRÌNH) ────────────────────────────
# Theo tiến trình chứ không phải Redis: chạy nhiều uvicorn worker thì mỗi worker
# giữ bản riêng — mỗi câu SQL bị chạy nhiều nhất `số worker` lần mỗi TTL thay vì
# một lần. Vẫn giảm tải cỡ hai bậc mà không phải thêm một dịch vụ nữa vào compose.
CACHE_TTL = float(os.environ.get("HDOS_QUERY_CACHE_TTL", "60"))

# Chặn trên số câu SQL giữ lại. Cần vì khoá cache là NGUYÊN VĂN câu SQL, mà nhiều
# endpoint f-string giá trị từ query string thẳng vào SQL (ngày, tên khoa, phân
# trang) → số câu khác nhau về lý thuyết là không giới hạn.
CACHE_MAX = int(os.environ.get("HDOS_QUERY_CACHE_MAX", "512"))

_cache: dict[str, tuple[float, list[dict]]] = {}     # sql → (hạn dùng, dòng)
_cache_lock = threading.Lock()

# ── L2: cache dùng chung trên Redis (tuỳ chọn) ───────────────────────────────
# Không đặt biến này thì toàn bộ phần L2 nằm im, hành vi y hệt bản chỉ có L1.
REDIS_URL = os.environ.get("HDOS_REDIS_URL", "").strip()

# Tiền tố riêng để `cache_clear()` xoá đúng phần của mình. Redis có thể dùng chung
# với dịch vụ khác trên .60 (máy này chạy nhiều dự án) nên TUYỆT ĐỐI không FLUSHDB.
_REDIS_PREFIX = "hdos:q:"

# Redis hỏng thì nghỉ chơi bấy nhiêu giây rồi thử lại, thay vì tắt vĩnh viễn. Tắt
# vĩnh viễn nghĩa là Redis restart xong app vẫn không dùng lại cho tới khi deploy.
_REDIS_COOLDOWN = 30.0

# Chặn trên kích thước một mục đẩy lên L2. Vài endpoint trả bảng phân trang lớn;
# nhồi cả MB qua Redis cho mỗi câu thì phần thắng về mạng ăn hết phần thắng về
# Trino. Mục lớn hơn ngưỡng vẫn được L1 giữ, chỉ không chia sẻ sang worker khác.
_REDIS_MAX_BYTES = int(os.environ.get("HDOS_REDIS_MAX_BYTES", "262144"))

_redis = None
_redis_lock = threading.Lock()
_redis_nghi_toi = 0.0          # time.monotonic() mà sau đó mới thử lại


def _redis_hong(e):
    """Ghi nhận L2 lỗi: nghỉ một nhịp rồi thử lại, KHÔNG tắt vĩnh viễn."""
    global _redis, _redis_nghi_toi
    _redis_nghi_toi = time.monotonic() + _REDIS_COOLDOWN
    _redis = None
    print(f"[trino] cache L2 (redis) lỗi, tạm dùng L1 {_REDIS_COOLDOWN:.0f}s: {e}")


def _redis_client():
    """Client Redis còn dùng được, hoặc None (chưa cấu hình / đang nghỉ / lỗi)."""
    global _redis
    if not REDIS_URL or not cache_enabled():
        return None
    if time.monotonic() < _redis_nghi_toi:
        return None
    if _redis is not None:
        return _redis
    with _redis_lock:
        if _redis is not None:
            return _redis
        try:
            import redis                                     # noqa: PLC0415
            # Timeout NGẮN có chủ ý: L2 chỉ là đường tắt. Chờ Redis lâu hơn thời
            # gian chạy thẳng câu SQL trên Trino thì cache thành chỗ làm chậm.
            _redis = redis.Redis.from_url(
                REDIS_URL, socket_timeout=0.5, socket_connect_timeout=0.5,
                retry_on_timeout=False, health_check_interval=30,
            )
            return _redis
        except Exception as e:                               # thiếu lib / URL sai
            _redis_hong(e)
            return None


def _khoa_l2(sql):
    """Khoá L2 = băm của câu SQL. Băm chứ không dùng nguyên văn vì câu SQL ở đây
    dài hàng KB và có tiếng Việt — khoá Redis nên ngắn và thuần ASCII."""
    return _REDIS_PREFIX + hashlib.sha256(sql.encode("utf-8")).hexdigest()


def _l2_get(sql):
    """Dòng lấy từ L2, hoặc None. Mọi lỗi đều nuốt — L2 hỏng chỉ là chậm đi."""
    r = _redis_client()
    if r is None:
        return None
    try:
        raw = r.get(_khoa_l2(sql))
        return json.loads(raw) if raw else None
    except Exception as e:
        _redis_hong(e)
        return None


def _l2_put(sql, rows):
    """Đẩy `rows` lên L2 (bỏ qua nếu quá lớn hoặc L2 không dùng được)."""
    r = _redis_client()
    if r is None:
        return
    try:
        raw = json.dumps(rows, ensure_ascii=False, default=str).encode("utf-8")
        if len(raw) > _REDIS_MAX_BYTES:
            return
        r.set(_khoa_l2(sql), raw, ex=max(1, int(CACHE_TTL)))
    except Exception as e:
        _redis_hong(e)

# Khoá theo từng câu SQL để N request cùng hỏi một câu chỉ tốn MỘT lượt Trino
# (single-flight). Không có nó thì đúng lúc TTL vừa hết, mọi tab đang mở cùng
# trượt cache một lượt và ta quay lại y cảnh 8 request song song đo được ở trên.
_inflight: dict[str, tuple[threading.Lock, int]] = {}
_inflight_lock = threading.Lock()


def _cache_get(sql):
    """Bản SAO của kết quả còn hạn, hoặc None.

    Sao chứ không trả thẳng: caller được phép sửa dòng trả về (service gắn thêm
    `bor_pct`, `type`…), mà đưa đúng object trong cache ra ngoài là để một request
    bẻ số của mọi request sau trong cả TTL.
    """
    now = time.monotonic()
    with _cache_lock:
        hit = _cache.get(sql)
        if hit is None or hit[0] <= now:
            return None
        return [dict(r) for r in hit[1]]


def _cache_put(sql, rows):
    """Giữ BẢN SAO của `rows` (xem `_cache_get`), dọn chỗ khi chạm trần."""
    now = time.monotonic()
    with _cache_lock:
        if len(_cache) >= CACHE_MAX:
            for k in [k for k, v in _cache.items() if v[0] <= now]:
                del _cache[k]
            if len(_cache) >= CACHE_MAX:      # toàn bộ còn hạn → xoá sạch, làm lại
                _cache.clear()
        _cache[sql] = (now + CACHE_TTL, [dict(r) for r in rows])


@contextmanager
def _single_flight(sql):
    """Chỉ MỘT luồng chạy `sql` một lúc; luồng khác cùng câu xếp hàng chờ.

    Đếm số luồng đang chờ để xoá khoá khi câu cuối cùng xong — `_inflight` không
    được phép phình theo số câu SQL đã từng chạy.
    """
    with _inflight_lock:
        lock, waiters = _inflight.get(sql) or (threading.Lock(), 0)
        _inflight[sql] = (lock, waiters + 1)
    try:
        with lock:
            yield
    finally:
        with _inflight_lock:
            lock, waiters = _inflight[sql]
            if waiters <= 1:
                del _inflight[sql]
            else:
                _inflight[sql] = (lock, waiters - 1)


def cache_enabled():
    """Cache có đang bật không — nơi khác hỏi trước khi nạp trước song song."""
    return CACHE_TTL > 0


def cache_clear():
    """Xoá sạch cache (cả L1 lẫn L2). Dành cho test và thao tác tay sau khi nạp
    dữ liệu.

    L2 xoá THEO TIỀN TỐ, không FLUSHDB: Redis có thể đang phục vụ dịch vụ khác
    trên cùng máy .60, xoá sạch cả DB là đụng vào phần của người khác.
    """
    with _cache_lock:
        _cache.clear()
    r = _redis_client()
    if r is None:
        return
    try:
        for k in r.scan_iter(match=_REDIS_PREFIX + "*", count=500):
            r.delete(k)
    except Exception as e:
        _redis_hong(e)


# ── Kết nối Trino, dùng lại theo luồng ───────────────────────────────────────
# Handler đồng bộ của FastAPI chạy trên threadpool có luồng SỐNG LÂU, nên kết nối
# gắn vào `threading.local()` sống theo luồng đó và được dùng lại cho mọi câu SQL
# sau. `trino.dbapi.Connection` KHÔNG an toàn đa luồng — vì thế phải là thread
# local chứ không phải một pool dùng chung.
_ket_noi = threading.local()


def _mo_ket_noi():
    return trino.dbapi.connect(
        host=TRINO_HOST, port=TRINO_PORT, user=TRINO_USER,
        catalog=CATALOG, schema=SCHEMA, timezone=TRINO_TIMEZONE,
    )


def _conn():
    c = getattr(_ket_noi, "conn", None)
    if c is None:
        c = _ket_noi.conn = _mo_ket_noi()
    return c


def _bo_ket_noi():
    c = getattr(_ket_noi, "conn", None)
    _ket_noi.conn = None
    if c is not None:
        try:
            c.close()
        except Exception:
            pass


def _chay(sql):
    cur = _conn().cursor()
    cur.execute(sql)
    cols = [d[0] for d in cur.description]
    return [{c: _jsonify(v) for c, v in zip(cols, row)} for row in cur.fetchall()]


def _execute(sql):
    """Gửi câu SQL sang Trino thật — không qua cache.

    Thử lại ĐÚNG MỘT LẦN và CHỈ khi lỗi ở tầng kết nối (`OSError` — thư viện
    `requests` mà trino dùng cho mọi lỗi mạng đều kế thừa từ đây). Kết nối dùng
    lại thì có ngày Trino đóng đầu bên kia, lần dùng sau mới phát hiện; mở lại là
    xong. KHÔNG bắt Exception trơn: lỗi SQL (bảng chưa có, cú pháp sai) mà thử
    lại thì chỉ tốn gấp đôi thời gian để nhận đúng lỗi đó lần nữa.
    """
    try:
        return _chay(sql)
    except OSError:
        _bo_ket_noi()
        return _chay(sql)


def query(sql):
    """Chạy SQL trên Trino, trả list[dict] (mỗi dòng = {cột: giá trị}).

    Kết quả được cache `CACHE_TTL` giây (xem docstring module). LỖI KHÔNG ĐƯỢC
    CACHE — bảng chưa nạp phải được thử lại ở request sau, chứ không bị đóng đinh
    là "không có" suốt cả TTL.
    """
    if not cache_enabled():
        return _execute(sql)

    rows = _cache_get(sql)
    if rows is not None:
        return rows

    with _single_flight(sql):
        # Hỏi lại: luồng giữ khoá trước ta có thể vừa nạp xong đúng câu này.
        rows = _cache_get(sql)
        if rows is not None:
            return rows
        # L2 trước khi phiền tới Trino: worker anh em có thể đã chạy câu này rồi.
        rows = _l2_get(sql)
        if rows is not None:
            _cache_put(sql, rows)         # kéo xuống L1 để lần sau khỏi đi mạng
            return rows
        rows = _execute(sql)
        _cache_put(sql, rows)
        _l2_put(sql, rows)
        return rows


def query_or(sql, fallback):
    """Như query() nhưng nuốt lỗi → trả fallback (mock). Demo không chết."""
    try:
        return query(sql)
    except Exception as e:                     # Trino down / bảng chưa build / SQL sai
        print(f"[trino] query lỗi, dùng fallback: {e}")
        return fallback


def dmy(date_iso):
    """'2026-06-26' → '26/06' — gắn ngày dữ liệu thật vào trend của KPI card."""
    s = str(date_iso)
    return f"{s[8:10]}/{s[5:7]}"
