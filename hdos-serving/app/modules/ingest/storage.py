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
RAW_PREFIX = os.environ.get("HDOS_RAW_PREFIX", "hdos-raw")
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
        f"{RAW_PREFIX}/{table}/ingest_date={ingest_date}/"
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
    """Liệt kê các lô đã nhận của một bảng (mới nhất trước) — để đối soát."""
    resp = client().list_objects_v2(
        Bucket=BUCKET, Prefix=f"{RAW_PREFIX}/{table}/", MaxKeys=1000
    )
    objs = resp.get("Contents", [])
    objs.sort(key=lambda o: o["LastModified"], reverse=True)
    return [
        {
            "path": f"s3://{BUCKET}/{o['Key']}",
            "bytes": o["Size"],
            "last_modified": o["LastModified"].isoformat(),
        }
        for o in objs[:limit]
    ]
