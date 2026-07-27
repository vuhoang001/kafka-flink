"""Trino client — đọc gold marts/dim/fact (Iceberg) cho hdos-serving.

hdos-serving chạy cùng network `confluent` với Trino → host mặc định `trino:8080`.
Data đọc từ catalog `iceberg`, schema `hdos_gold` (bucket riêng hdos-warehouse).

Triết lý: KHÔNG để demo chết khi warehouse chưa sẵn. `query_or(sql, fallback)` gặp
lỗi (Trino tắt / bảng chưa build) → trả `fallback` (mock cũ) + log, app vẫn chạy.
"""

import os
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


def query(sql):
    """Chạy SQL trên Trino, trả list[dict] (mỗi dòng = {cột: giá trị})."""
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
