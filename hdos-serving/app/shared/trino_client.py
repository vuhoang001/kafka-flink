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
"""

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
    """Xoá sạch cache. Dành cho test và thao tác tay sau khi nạp dữ liệu."""
    with _cache_lock:
        _cache.clear()


def _execute(sql):
    """Gửi câu SQL sang Trino thật — không qua cache."""
    conn = trino.dbapi.connect(
        host=TRINO_HOST, port=TRINO_PORT, user=TRINO_USER,
        catalog=CATALOG, schema=SCHEMA, timezone=TRINO_TIMEZONE,
    )
    try:
        cur = conn.cursor()
        cur.execute(sql)
        cols = [d[0] for d in cur.description]
        return [{c: _jsonify(v) for c, v in zip(cols, row)} for row in cur.fetchall()]
    finally:
        conn.close()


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
        rows = _execute(sql)
        _cache_put(sql, rows)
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
