#!/usr/bin/env python3
"""XOÁ dữ liệu HDOS — silver (Trino) + NDJSON mock trong raw zone (MinIO). CHỈ XOÁ.

    python tools/data_wipe.py --dry-run                    # in kế hoạch, không đụng gì
    python tools/data_wipe.py                              # xoá cả 2 tầng, 33 bảng
    python tools/data_wipe.py --only fact_kham_chua_benh   # một bảng (lặp được)
    python tools/data_wipe.py --keep-raw                   # chỉ xoá silver
    python tools/data_wipe.py --keep-silver                # chỉ xoá raw

Tách khỏi `seed_reset.py` ngày 28/07/2026 khi bộ sinh dữ liệu chuyển sang
`dan_work/seed_connected_50.py`: phần XOÁ dùng lại được cho mọi nguồn, còn phần
NẠP thì gắn chặt với định dạng của từng bộ sinh. Gộp hai việc vào một script
khiến muốn xoá cũng phải kéo theo `seed_build.py` và cả thư mục `seed/*.csv`.

`seed_reset.py` VẪN CÒN và vẫn tự xoá trước khi nạp — script này không thay thế
nó, chỉ cho phép xoá mà không phải nạp lại bằng CSV.

RANH GIỚI AN TOÀN — đọc kỹ trước khi sửa (xem `app/modules/ingest/storage.py`):

    hdos-raw/        DỮ LIỆU THẬT bên thứ ba bắn sang. SCRIPT NÀY KHÔNG BAO GIỜ
                     CHẠM TỚI. Đừng thêm cờ để xoá nó.
    hdos-raw-seed/   dữ liệu mock của ta. Đây là thứ bị xoá.

Lô ingest được định tuyến vào prefix nào là theo trường `source` của lô, khớp với
tập đóng `storage.SEED_SOURCES`. Bộ sinh mới mà quên khai `source` (hoặc khai tên
không có trong tập đó) sẽ ghi thẳng vào `hdos-raw/` — nghĩa là script này KHÔNG
dọn được, và dữ liệu mock nằm lẫn trong vùng mang tên "dữ liệu thật". Thêm bộ sinh
thì thêm tên vào `SEED_SOURCES` TRƯỚC khi nạp lần đầu.

Xoá silver bằng `DELETE FROM`, không `DROP TABLE`: giữ nguyên schema + vị trí bảng
đã đăng ký với Polaris. DROP xong thì catalog mất bản đồ bảng và phải chạy lại
`tools/register_silver_to_polaris.py`.
"""

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.modules.ingest.schemas import INGEST_TABLES  # noqa: E402

# Thứ tự trong hợp đồng đã là dim trước fact; xoá thì đi NGƯỢC lại (fact trước)
# cho đúng chiều phụ thuộc khoá ngoại.
ALL_TABLES = list(INGEST_TABLES)


def wipe_silver(tables: list[str], dry: bool) -> int:
    import trino

    schema_full = os.environ.get("HDOS_SILVER_SCHEMA", "hdos_silver.hdos_silver")
    catalog, schema = schema_full.split(".", 1)
    host = os.environ.get("TRINO_HOST", "192.168.100.60")
    port = int(os.environ.get("TRINO_PORT", "8080"))
    print(f"[xoá silver] {catalog}.{schema} qua Trino {host}:{port}")

    cur = trino.dbapi.connect(host=host, port=port,
                              user=os.environ.get("TRINO_USER", "hdos"),
                              catalog=catalog, schema=schema).cursor()
    cur.execute(
        "SELECT table_name FROM information_schema.tables WHERE table_schema = ?",
        (schema,))
    ton_tai = {r[0] for r in cur.fetchall()}

    tong = 0
    for t in reversed(tables):
        if t not in ton_tai:
            print(f"  - {t:38s} chưa có bảng, bỏ qua")
            continue
        cur.execute(f"SELECT count(*) FROM {catalog}.{schema}.{t}")
        truoc = cur.fetchall()[0][0]
        tong += truoc
        if dry:
            print(f"  - {t:38s} {truoc:6d} dòng (dry-run)")
            continue
        cur.execute(f"DELETE FROM {catalog}.{schema}.{t}")
        cur.fetchall()
        print(f"  - {t:38s} {truoc:6d} → 0")
    return tong


def purge_raw(tables: list[str], dry: bool) -> int:
    """Xoá NDJSON mock — CHỈ prefix seed. Xem cảnh báo ở docstring đầu file."""
    import boto3
    from botocore.config import Config

    bucket = os.environ.get("MINIO_BUCKET_HDOS", "hdos-warehouse")
    prefix = os.environ.get("HDOS_RAW_SEED_PREFIX", "hdos-raw-seed")
    if prefix.strip("/") == os.environ.get("HDOS_RAW_PREFIX", "hdos-raw").strip("/"):
        # Cấu hình sai kiểu này biến script thành công cụ xoá dữ liệu partner.
        # Dừng hẳn, đừng cố đoán ý.
        raise SystemExit(
            "TỪ CHỐI CHẠY: HDOS_RAW_SEED_PREFIX đang trỏ trùng HDOS_RAW_PREFIX "
            f"({prefix!r}) — đó là vùng dữ liệu THẬT. Sửa biến môi trường trước.")

    s3 = boto3.client(
        "s3", endpoint_url=os.environ.get("MINIO_ENDPOINT", "http://192.168.100.66:9001"),
        aws_access_key_id=os.environ.get("AWS_ACCESS_KEY_ID", ""),
        aws_secret_access_key=os.environ.get("AWS_SECRET_ACCESS_KEY", ""),
        region_name=os.environ.get("AWS_REGION", "us-east-1"),
        config=Config(s3={"addressing_style": "path"}))
    print(f"[xoá raw] s3://{bucket}/{prefix}/")

    tong = 0
    for t in tables:
        keys, token = [], None
        while True:
            kw = {"Bucket": bucket, "Prefix": f"{prefix}/{t}/"}
            if token:
                kw["ContinuationToken"] = token
            resp = s3.list_objects_v2(**kw)
            keys += [o["Key"] for o in resp.get("Contents", [])]
            if not resp.get("IsTruncated"):
                break
            token = resp["NextContinuationToken"]
        if not keys:
            continue
        tong += len(keys)
        if dry:
            print(f"  - {t:38s} {len(keys):5d} object (dry-run)")
            continue
        for i in range(0, len(keys), 1000):
            s3.delete_objects(Bucket=bucket,
                              Delete={"Objects": [{"Key": k} for k in keys[i:i + 1000]]})
        print(f"  - {t:38s} {len(keys):5d} object đã xoá")
    return tong


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", action="append", help="chỉ xử lý bảng này (lặp được)")
    ap.add_argument("--keep-raw", action="store_true", help="không xoá raw, chỉ silver")
    ap.add_argument("--keep-silver", action="store_true", help="không xoá silver, chỉ raw")
    ap.add_argument("--dry-run", action="store_true", help="chỉ in kế hoạch")
    args = ap.parse_args()

    tables = ALL_TABLES
    if args.only:
        la = set(args.only)
        if la - set(ALL_TABLES):
            raise SystemExit(f"Bảng không có trong hợp đồng ingest: {sorted(la - set(ALL_TABLES))}")
        tables = [t for t in ALL_TABLES if t in la]

    if args.keep_raw and args.keep_silver:
        raise SystemExit("--keep-raw và --keep-silver cùng lúc thì không còn gì để xoá.")

    print(f"{len(tables)} bảng" + ("  (DRY-RUN, không đụng dữ liệu)" if args.dry_run else ""))
    print()

    rows = objs = 0
    if not args.keep_silver:
        rows = wipe_silver(tables, args.dry_run)
        print()
    if not args.keep_raw:
        objs = purge_raw(tables, args.dry_run)
        print()

    verb = "sẽ xoá" if args.dry_run else "đã xoá"
    print(f"{verb}: {rows} dòng silver, {objs} object raw.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
