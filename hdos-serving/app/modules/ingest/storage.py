"""Ghi batch dimension xuống raw zone trên MinIO (bucket hdos-warehouse).

Layout:
    s3://hdos-warehouse/hdos-raw/<ten_bang>/ingest_date=YYYY-MM-DD/<ten_bang>_<ts>_<batch>.json

APPEND-ONLY: mỗi lần bên thứ ba gọi API là một object MỚI (tên có timestamp +
batch id ngẫu nhiên), không bao giờ đè object cũ. Muốn replay/audit thì đọc lại
đúng file của lần bắn đó.

Format là NDJSON (mỗi dòng một JSON object) — mỗi dòng đọc độc lập được, nên
replay bằng công cụ nào cũng xong, không cần parse cả file.

Partition theo `ingest_date` (ngày NHẬN, không phải ngày nghiệp vụ): thư mục
`ingest_date=YYYY-MM-DD` là quy ước Hive-style nên mọi engine đọc cả thư mục đều
tự nhận ra nó là cột partition.
"""

import json
import os
import uuid
from datetime import datetime, timezone

import boto3
from botocore.config import Config

BUCKET = os.environ.get("MINIO_BUCKET_HDOS", "hdos-warehouse")

# HAI PREFIX TÁCH RỜI, và đây là RANH GIỚI AN TOÀN chứ không phải để cho gọn:
#
#   hdos-raw/       DỮ LIỆU THẬT (bên thứ ba bắn sang). KHÔNG CÔNG CỤ NÀO của ta
#                   được phép xoá prefix này.
#   hdos-raw-seed/  dữ liệu mock do `tools/seed_reset.py` nạp. `seed-reset` xoá
#                   sạch prefix này mỗi lần chạy.
#
# Trước đây cả hai nằm chung `hdos-raw/`, nên `seed-reset` (vốn xoá raw để reset
# cho sạch) sẽ CUỐN THEO cả lô thật của partner ngay khi họ bắt đầu bắn — mà raw
# lúc đó cũng không còn là đường cứu hộ vì chính nó bị xoá. Tách prefix biến việc
# đó thành bất khả thi về mặt cấu trúc, thay vì trông chờ vào một câu kiểm tra.
RAW_PREFIX = os.environ.get("HDOS_RAW_PREFIX", "hdos-raw")
RAW_SEED_PREFIX = os.environ.get("HDOS_RAW_SEED_PREFIX", "hdos-raw-seed")

# Lô khai `source` nằm trong tập này thì coi là dữ liệu mock và định tuyến sang
# prefix seed. Tập ĐÓNG và khai ngay tại đây, cố ý: nếu để "hễ source chứa chữ
# seed" thì một bên gửi thật đặt tên `hospital_seeding` sẽ lọt vào vùng bị xoá
# định kỳ. Thêm công cụ seed mới thì thêm tên vào đây.
#
# `simulator` + `excel-seed` THÊM 27/07/2026 — cả hai đều là công cụ mock của
# CHÍNH TA nhưng trước đó rơi vào nhánh "không phải seed" nên ghi thẳng vào
# `hdos-raw/`. Hai hậu quả đã xảy ra thật, không phải giả định:
#   * Mock nằm trong vùng mang tên "dữ liệu thật" ⇒ cả bên mình lẫn bên dựng DAG
#     đều tin `hdos-raw/` là dữ liệu partner. Lúc dọn sự cố kiểu ngày 27/07, cả
#     hai bên đều tưởng đang bàn chuyện xoá dữ liệu thật của đối tác.
#   * `purge_raw` chỉ quét prefix seed nên KHÔNG BAO GIỜ dọn được chúng. 62 object
#     seed sót lại từ trước khi tách prefix đã kẹt vĩnh viễn ở `hdos-raw/` đúng vì
#     vậy, và mỗi chu kỳ lại bị đọc lại rồi loại lại ở phía lake.
#
# ĐÁNH ĐỔI PHẢI BIẾT: từ đây `make seed-reset` sẽ XOÁ luôn dữ liệu simulator, vì
# nó xoá sạch prefix seed. Đó là lựa chọn có chủ ý — simulator vốn là dữ liệu sinh
# ra được lại bất cứ lúc nào, còn cái giá của việc để nó lẫn vào vùng không dọn
# được thì vừa phải trả bằng một sự cố mất ~10.500 dòng/chu kỳ.
# `seed_connected_50` THÊM 28/07/2026 — bộ sinh mới ở `dan_work/`, nạp bằng
# `tools/danwork_load.py`. Chính bộ sinh khai `_source` bằng tên này (hằng `SOURCE`
# trong `dan_work/seed_connected_50.py`); đổi tên ở một trong hai chỗ mà quên chỗ
# kia thì lô rơi vào `hdos-raw/` và `data_wipe.py` không dọn được nữa —
# `danwork_load.py` kiểm tra ngay lúc khởi động và từ chối chạy nếu lệch.
SEED_SOURCES = frozenset({"seed_reset", "seed_build", "simulator", "excel-seed",
                          "seed_connected_50"})


def prefix_for(source: str | None) -> str:
    """Prefix raw cho một lô. Không khai source ⇒ coi là dữ liệu THẬT.

    Mặc định nghiêng về phía an toàn: đoán nhầm dữ liệu thật thành seed thì lần
    `seed-reset` sau xoá mất nó; đoán nhầm seed thành thật thì chỉ tồn lại vài
    file mock, dọn tay được. Hai kiểu sai không ngang giá nhau.
    """
    return RAW_SEED_PREFIX if source in SEED_SOURCES else RAW_PREFIX
# MinIO chạy trên máy .66 — không còn instance local nào. Cổng S3 là 9001 (9000
# trên máy đó là Hadoop IPC). Default để đúng host thật, tránh trường hợp thiếu
# biến môi trường lại âm thầm trỏ về container `minio` đã gỡ.
ENDPOINT = os.environ.get("MINIO_ENDPOINT", "http://192.168.100.66:9001")

_client = None


def client():
    """boto3 S3 client trỏ vào MinIO (khởi tạo lazy, dùng lại cho mọi request)."""
    global _client
    if _client is None:
        _client = boto3.client(
            "s3",
            endpoint_url=ENDPOINT,
            aws_access_key_id=os.environ.get("AWS_ACCESS_KEY_ID", ""),
            aws_secret_access_key=os.environ.get("AWS_SECRET_ACCESS_KEY", ""),
            region_name=os.environ.get("AWS_REGION", "us-east-1"),
            # MinIO cần path-style (bucket nằm trong path, không phải subdomain)
            config=Config(s3={"addressing_style": "path"}, retries={"max_attempts": 3}),
        )
    return _client


def write_batch(table: str, rows: list[dict], source: str | None = None) -> dict:
    """Ghi 1 lô bản ghi thành 1 object NDJSON. Trả về metadata của lô."""
    now = datetime.now(timezone.utc)
    batch_id = uuid.uuid4().hex[:8]
    ingest_date = now.strftime("%Y-%m-%d")
    ts = now.strftime("%Y%m%dT%H%M%S")

    key = (
        f"{prefix_for(source)}/{table}/ingest_date={ingest_date}/"
        f"{table}_{ts}_{batch_id}.json"
    )

    # Gắn metadata ingest vào từng dòng để truy vết được lô nào, lúc nào, ai bắn.
    ingested_at = now.isoformat()
    body = "\n".join(
        json.dumps(
            {**row, "_ingested_at": ingested_at, "_batch_id": batch_id, "_source": source},
            ensure_ascii=False,
        )
        for row in rows
    ).encode("utf-8")

    client().put_object(
        Bucket=BUCKET,
        Key=key,
        Body=body,
        ContentType="application/x-ndjson",
        Metadata={"table": table, "batch-id": batch_id, "rows": str(len(rows))},
    )

    return {
        "batch_id": batch_id,
        "rows": len(rows),
        "ingest_date": ingest_date,
        "ingested_at": ingested_at,
        "path": f"s3://{BUCKET}/{key}",
        "bytes": len(body),
    }


def list_batches(table: str, limit: int = 50) -> list[dict]:
    """Liệt kê các lô đã nhận của một bảng (mới nhất trước) — để đối soát.

    Quét CẢ HAI prefix và gắn nhãn `zone`. Endpoint này dùng để đối soát với bên
    gửi ("tôi bắn lúc 14:03, bên anh nhận được chưa?") nên chỉ quét prefix thật sẽ
    làm lô seed biến mất khỏi kết quả — người dùng lại tưởng chưa nhận được gì.
    Nhãn `zone` để phân biệt ngay trên kết quả, khỏi phải đoán từ đường dẫn.
    """
    objs = []
    for zone, prefix in (("real", RAW_PREFIX), ("seed", RAW_SEED_PREFIX)):
        resp = client().list_objects_v2(
            Bucket=BUCKET, Prefix=f"{prefix}/{table}/", MaxKeys=1000
        )
        objs += [(zone, o) for o in resp.get("Contents", [])]
    objs.sort(key=lambda x: x[1]["LastModified"], reverse=True)
    return [
        {
            "zone": zone,
            "path": f"s3://{BUCKET}/{o['Key']}",
            "bytes": o["Size"],
            "last_modified": o["LastModified"].isoformat(),
        }
        for zone, o in objs[:limit]
    ]
