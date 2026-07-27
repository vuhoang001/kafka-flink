#!/usr/bin/env python3
"""Đọc NDJSON đã nằm ở raw zone rồi POST lại qua API ingest để dựng bảng silver.

VÌ SAO CẦN: bảng Iceberg silver được tạo LƯỜI — `silver._ensure_table()` gọi
`create_table()` ngay trong request POST. Không có POST nào thì không có bảng nào,
dù schema đã khai đủ trong `ingest/schemas.py`. Và raw KHÔNG tự chảy sang silver:
không có job batch nào quét bucket, silver chỉ được ghi đồng bộ trong request.

Chuyện này đã xảy ra thật: bộ sinh mock M04 của bên .66 ghi NDJSON THẲNG vào bucket
(bỏ qua API, vì lúc đó API chưa có schema M04), nên file nằm ở `hdos-raw/<bảng>/` mà
không bảng silver nào được tạo. Script này gỡ đúng chỗ kẹt đó — và nói chung là
đường replay raw → silver mỗi khi silver hỏng mà raw vẫn còn.

LƯU Ý: `make seed-reset` xoá raw của prefix SEED (`hdos-raw-seed/`), KHÔNG đụng
`hdos-raw/` mà script này đọc — xem `purge_raw` trong tools/seed_reset.py. (Câu cũ
ở đây ghi "seed-reset nay XOÁ CẢ RAW" là sai kể từ khi hai prefix được tách; sửa
27/07/2026, vì tin theo nó thì sẽ đi tìm dữ liệu ở nhầm chỗ đúng lúc cần cứu hộ.)
Từ 27/07/2026 `simulator` và `excel-seed` cũng ghi vào prefix seed, nên thứ còn lại
ở `hdos-raw/` chỉ là dữ liệu bên thứ ba bắn thật hoặc lô nạp ngoài quy trình.

AN TOÀN KHI CHẠY LẠI: silver upsert theo khoá tự nhiên (`overwrite` + `In(key, …)`),
bắn lại cùng khoá là CẬP NHẬT chứ không nhân đôi. Nhưng RAW thì append-only — mỗi
lần chạy đẻ thêm một file lô mới. Đó là chủ ý (giữ vết mọi lần nạp), chỉ cần biết
để đừng hoảng khi thấy số file tăng.

Chạy TRONG container hdos-serving (nó có sẵn boto3, credential MinIO và tới được API):

    docker cp tools/replay_raw_to_ingest.py hdos-serving:/tmp/
    docker exec hdos-serving python /tmp/replay_raw_to_ingest.py --tables m04
    docker exec hdos-serving python /tmp/replay_raw_to_ingest.py --list
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request

import boto3
import botocore.config

API = os.environ.get("REPLAY_API", "http://localhost:8000")
BUCKET = os.environ.get("MINIO_BUCKET_HDOS", "hdos-warehouse")
RAW_PREFIX = os.environ.get("HDOS_RAW_PREFIX", "hdos-raw")

# Cột phong bì do `storage.write_batch` gắn thêm, KHÔNG phải dữ liệu nghiệp vụ.
# Bỏ trước khi POST để replay đúng payload gốc; lô mới sẽ được gắn meta mới.
META_COLS = ("_ingested_at", "_batch_id", "_source")

# Nhóm bảng thường replay cùng nhau. DIM TRƯỚC FACT có chủ ý: fact tham chiếu dim,
# nạp dim trước thì lúc soi dữ liệu bằng Trino đã join ra tên ngay, không phải chờ.
NHOM = {
    "m04": [
        "dim_phong_mo", "dim_dich_vu", "dim_trang_thai_phong_mo", "dim_dvt",
        "dim_tai_bien", "dim_tu_vong", "dim_date",
        "fact_phau_thuat",
    ],
}


def s3_client():
    return boto3.client(
        "s3",
        endpoint_url=os.environ["MINIO_ENDPOINT"],
        aws_access_key_id=os.environ["AWS_ACCESS_KEY_ID"],
        aws_secret_access_key=os.environ["AWS_SECRET_ACCESS_KEY"],
        region_name=os.environ.get("AWS_REGION", "us-east-1"),
        config=botocore.config.Config(s3={"addressing_style": "path"}),
    )


def liet_ke_bang(s3) -> list[str]:
    """Các bảng đang có mặt trong raw zone."""
    p = f"{RAW_PREFIX}/"
    r = s3.list_objects_v2(Bucket=BUCKET, Prefix=p, Delimiter="/")
    return sorted(c["Prefix"][len(p):].rstrip("/") for c in r.get("CommonPrefixes", []))


def doc_rows(s3, table: str) -> list[dict]:
    """Gom mọi dòng NDJSON của một bảng, theo thứ tự khoá S3 (cũ → mới).

    Thứ tự QUAN TRỌNG: silver dedup trong lô theo kiểu "bản CUỐI thắng", nên file
    mới phải nằm sau file cũ thì bản ghi mới nhất mới là bản thắng. Khoá S3 có dạng
    `<bảng>_<timestamp>_<batch>.json` nên sắp theo khoá chính là sắp theo thời gian.
    """
    rows: list[dict] = []
    paginator = s3.get_paginator("list_objects_v2")
    keys = []
    for page in paginator.paginate(Bucket=BUCKET, Prefix=f"{RAW_PREFIX}/{table}/"):
        keys.extend(o["Key"] for o in page.get("Contents", []) if o["Key"].endswith(".json"))
    for key in sorted(keys):
        body = s3.get_object(Bucket=BUCKET, Key=key)["Body"].read().decode("utf-8")
        for line in body.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                # Một dòng rác không được kéo chết cả lô — raw vẫn giữ nguyên để soi lại.
                print(f"    [cảnh báo] dòng JSON hỏng trong {key}, bỏ qua")
                continue
            rows.append({k: v for k, v in row.items() if k not in META_COLS})
    return rows


def post(table: str, rows: list[dict], source: str) -> dict:
    body = json.dumps({"rows": rows, "source": source}, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        f"{API}/api/v1/ingest/{table}", data=body, method="POST",
        headers={"Content-Type": "application/json"},
    )
    key = os.environ.get("INGEST_API_KEY")
    if key:
        req.add_header("X-API-Key", key)
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        return {"status": "http_error", "code": e.code, "detail": e.read().decode()[:600]}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tables", default="m04",
                    help="tên nhóm (m04) hoặc danh sách bảng cách nhau bởi dấu phẩy")
    ap.add_argument("--source", default="replay_raw")
    ap.add_argument("--list", action="store_true", help="chỉ liệt kê bảng có trong raw rồi thoát")
    ap.add_argument("--dry-run", action="store_true", help="đọc và đếm, KHÔNG POST")
    a = ap.parse_args()

    s3 = s3_client()
    if a.list:
        for t in liet_ke_bang(s3):
            print(" ", t)
        return 0

    tables = NHOM.get(a.tables) or [t.strip() for t in a.tables.split(",") if t.strip()]
    co_that = set(liet_ke_bang(s3))

    loi = 0
    for t in tables:
        if t not in co_that:
            print(f"  {t:28s} KHÔNG CÓ trong raw — bỏ qua")
            continue
        rows = doc_rows(s3, t)
        if not rows:
            print(f"  {t:28s} raw rỗng — bỏ qua")
            continue
        if a.dry_run:
            print(f"  {t:28s} {len(rows):5d} dòng (dry-run, không POST)")
            continue
        res = post(t, rows, a.source)
        sil = res.get("silver", {})
        trang_thai = sil.get("status", "?")
        if res.get("status") != "ok" or trang_thai != "ok":
            loi += 1
            chi_tiet = res.get("detail") or sil.get("reason") or sil.get("detail") or ""
            print(f"  {t:28s} {len(rows):5d} dòng → LỖI: {trang_thai} {str(chi_tiet)[:200]}")
        else:
            print(f"  {t:28s} {len(rows):5d} dòng → silver ok ({sil.get('rows')} dòng vào {sil.get('table')})")

    print()
    print("XONG." if loi == 0 else f"XONG NHƯNG CÓ {loi} BẢNG LỖI.")
    return 1 if loi else 0


if __name__ == "__main__":
    sys.exit(main())
