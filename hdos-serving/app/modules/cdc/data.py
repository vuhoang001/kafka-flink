# CDC realtime — hằng số + fallback khi warehouse chưa sẵn sàng.

CDC_TABLE = "iceberg.hdos_bronze.patient_cdc"
SRC_TABLE = "public.tb_patient"           # bảng nguồn bên HIS

# Ngưỡng đánh giá độ tươi (giây). Flink checkpoint 60s → commit thưa nhất ~60s.
# Nhưng checkpoint KHÔNG có dữ liệu mới thì KHÔNG commit → bảng im lặng là bình
# thường khi HIS không ai sửa gì. Vì vậy ngưỡng phải rộng, đừng báo đỏ oan.
FRESH_SECONDS = 15 * 60          # < 15 phút: xanh
STALE_SECONDS = 60 * 60          # > 60 phút: vàng (nghi pipeline dừng)

# 5 chặng dữ liệu đi qua — frontend vẽ thành pipeline ngang.
STAGES = [
    {"key": "his",      "label": "HIS Postgres", "detail": "WAL · logical decoding"},
    {"key": "debezium", "label": "Debezium",     "detail": "replication slot"},
    {"key": "kafka",    "label": "Kafka",        "detail": "hdos.public.tb_patient"},
    {"key": "flink",    "label": "Flink",        "detail": "checkpoint 60s · exactly-once"},
    {"key": "iceberg",  "label": "Iceberg",      "detail": "upsert theo patientid"},
]

# Trino tắt / bảng chưa build → card vẫn hiện, UI không vỡ.
FALLBACK_CARD = {
    "label": "CDC bệnh nhân (realtime)",
    "value": 0,
    "trend": "chưa đọc được warehouse",
    "status": "warning",
}
