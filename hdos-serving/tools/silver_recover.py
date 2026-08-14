#!/usr/bin/env python3
"""KHÔI PHỤC catalog silver sau khi BUCKET bị xoá — dựng lại bucket + gỡ bảng mồ côi.

    python tools/silver_recover.py                  # chỉ CHẨN ĐOÁN, không sửa gì
    python tools/silver_recover.py --apply          # tạo bucket + DROP bảng mồ côi
    python tools/silver_recover.py --apply --only fact_thu_ngan

VÌ SAO CÓ FILE NÀY (14/08/2026). Bucket `hdos-warehouse` trên MinIO .66 biến mất
trong khi Polaris VẪN GIỮ metadata của 63 bảng trỏ vào đó. Hệ quả: mọi truy vấn
`hdos_silver.hdos_silver.*` chết ở tầng S3 —

    ICEBERG_CATALOG_ERROR: Failed to load table: hdos_silver.dim_date
      caused by: The specified bucket does not exist (S3 404)

— và vì serving giữ mock khi đọc hỏng, màn hình hiện lẫn lộn số bịa với số 0.
`seed_reset.py` KHÔNG tự thoát khỏi trạng thái này: bước xoá của nó chạy
`DELETE FROM`, mà DELETE cũng phải nạp metadata trước nên hỏng y hệt. Trino cũng
không DROP được vì `DROP TABLE` nạp bảng trước khi xoá. Lối ra duy nhất là gỡ
bảng THẲNG QUA POLARIS REST — nơi giữ danh mục, không cần đọc file metadata.

BA BƯỚC, ĐÚNG THỨ TỰ NÀY:

  1. `python tools/silver_recover.py --apply`   ← file này: bucket + danh mục sạch
  2. `INGEST_API_KEY=<key> make seed-reset-60`  ← ingest tự TẠO LẠI 63 bảng, nạp seed
  3. `make sim-check-60`                        ← chứng minh liên thông chưa đứt

"MỒ CÔI" ĐỊNH NGHĨA HẸP, CỐ Ý. Một bảng chỉ bị coi là mồ côi khi Polaris còn tên
nó NHƯNG dưới `s3://<bucket>/<namespace>/<bảng>/` không còn MỘT object nào. Không
dùng "loadTable lỗi" làm dấu hiệu: lỗi đó còn đến từ hết hạn token, sai scope hay
Polaris bận — gỡ nhầm một bảng CÒN FILE là mất dữ liệu thật, mà bước 2 không dựng
lại được cái nó chưa từng có trong seed. Bảng còn file thì tool NÓI RA và KHÔNG
đụng vào, kể cả khi bạn truyền --apply.

An toàn: mặc định chỉ in kế hoạch; DROP luôn gửi `purgeRequested=false` (không có
gì để purge, và cờ này chặn Polaris đi xoá nhầm chỗ khác); `--only` giới hạn phạm
vi. Không thêm dependency: urllib (stdlib) + boto3 — đúng bộ mà `seed_reset.py`
đã dùng, nên chạy được cả từ host lẫn trong container.

Biến môi trường (giống hệt ingest — xem app/modules/ingest/silver.py):
    INGEST_CATALOG_URI · INGEST_CATALOG_NAME · INGEST_CATALOG_CREDENTIAL
    INGEST_CATALOG_SCOPE · INGEST_SILVER_NAMESPACE · MINIO_BUCKET_HDOS
    MINIO_ENDPOINT · AWS_ACCESS_KEY_ID · AWS_SECRET_ACCESS_KEY · AWS_REGION
Chạy từ host thì nhớ ba chỗ phải đè như `make seed-reset-60` (MINIO_ENDPOINT trỏ
.66 chứ không phải tên DNS docker, và cặp AWS_* phải là POLARIS_S3_KEY/SECRET).
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

TIMEOUT = 30


# ── Polaris REST ────────────────────────────────────────────────────────────
def _lay_token(uri: str, credential: str, scope: str) -> str:
    """Đổi client_id:secret lấy access token. Polaris bắt OAuth2, không mở."""
    if ":" not in credential:
        raise SystemExit(
            "INGEST_CATALOG_CREDENTIAL phải có dạng <client_id>:<client_secret>"
        )
    client_id, client_secret = credential.split(":", 1)
    body = urllib.parse.urlencode(
        {
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": client_secret,
            "scope": scope,
        }
    ).encode()
    req = urllib.request.Request(f"{uri}/v1/oauth/tokens", data=body)
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return json.load(r)["access_token"]


def _prefix(uri: str, token: str, warehouse: str) -> str:
    """`overrides.prefix` của catalog — đoạn phải chèn vào mọi URL /v1/<prefix>/...

    Với Polaris nó trùng tên catalog, nhưng đọc từ /v1/config thì không phải đoán.
    """
    url = f"{uri}/v1/config?warehouse={urllib.parse.quote(warehouse)}"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        cfg = json.load(r)
    return cfg.get("overrides", {}).get("prefix") or warehouse


def _goi(url: str, token: str, method: str = "GET"):
    req = urllib.request.Request(
        url, headers={"Authorization": f"Bearer {token}"}, method=method
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            raw = r.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code} {method} {url} — {e.read()[:300].decode(errors='replace')}")


def liet_ke_bang(uri: str, token: str, prefix: str, ns: str) -> list[str]:
    url = f"{uri}/v1/{prefix}/namespaces/{urllib.parse.quote(ns)}/tables?pageSize=1000"
    d = _goi(url, token)
    return sorted(t["name"] for t in d.get("identifiers", []))


def go_bang(uri: str, token: str, prefix: str, ns: str, ten: str) -> None:
    """Gỡ tên bảng khỏi danh mục Polaris. purgeRequested=false — xem docstring."""
    url = (
        f"{uri}/v1/{prefix}/namespaces/{urllib.parse.quote(ns)}"
        f"/tables/{urllib.parse.quote(ten)}?purgeRequested=false"
    )
    _goi(url, token, method="DELETE")


# ── S3 ──────────────────────────────────────────────────────────────────────
def _s3():
    import boto3

    return boto3.client(
        "s3",
        endpoint_url=os.environ.get("MINIO_ENDPOINT", "http://192.168.100.66:9001"),
        aws_access_key_id=os.environ.get("AWS_ACCESS_KEY_ID", ""),
        aws_secret_access_key=os.environ.get("AWS_SECRET_ACCESS_KEY", ""),
        region_name=os.environ.get("AWS_REGION", "us-east-1"),
    )


def bucket_ton_tai(s3, bucket: str) -> bool:
    try:
        s3.head_bucket(Bucket=bucket)
        return True
    except Exception:
        return False


def so_object(s3, bucket: str, prefix: str) -> int:
    """Đếm tối đa 1 — chỉ cần biết CÓ hay KHÔNG, không cần quét cả cây."""
    r = s3.list_objects_v2(Bucket=bucket, Prefix=prefix, MaxKeys=1)
    return r.get("KeyCount", 0)


# ── Chính ───────────────────────────────────────────────────────────────────
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", action="store_true", help="THỰC SỰ tạo bucket + DROP bảng mồ côi")
    ap.add_argument("--only", action="append", default=[], help="chỉ xét bảng này (lặp được)")
    args = ap.parse_args()

    uri = os.environ.get("INGEST_CATALOG_URI")
    warehouse = os.environ.get("INGEST_CATALOG_NAME", "hdos_silver")
    credential = os.environ.get("INGEST_CATALOG_CREDENTIAL")
    scope = os.environ.get("INGEST_CATALOG_SCOPE", "PRINCIPAL_ROLE:ALL")
    ns = os.environ.get("INGEST_SILVER_NAMESPACE", "hdos_silver")
    bucket = os.environ.get("MINIO_BUCKET_HDOS", "hdos-warehouse")

    if not uri or not credential:
        print(
            "Thiếu INGEST_CATALOG_URI / INGEST_CATALOG_CREDENTIAL.\n"
            "Hai biến này CHỈ có trong .env trên .60 — xem .env.example.",
            file=sys.stderr,
        )
        return 2

    print(f"Catalog {warehouse}  ·  namespace {ns}  ·  bucket s3://{bucket}/")
    print(f"Chế độ: {'ÁP DỤNG THẬT' if args.apply else 'chỉ chẩn đoán (thêm --apply để sửa)'}\n")

    s3 = _s3()

    # 1. Bucket
    if bucket_ton_tai(s3, bucket):
        print(f"[bucket] s3://{bucket}/ — CÓ")
    elif args.apply:
        s3.create_bucket(Bucket=bucket)
        print(f"[bucket] s3://{bucket}/ — ĐÃ TẠO LẠI")
    else:
        print(f"[bucket] s3://{bucket}/ — KHÔNG CÓ (sẽ tạo khi --apply)")
        return 1

    # 2. Danh mục
    try:
        token = _lay_token(uri, credential, scope)
        prefix = _prefix(uri, token, warehouse)
        bang = liet_ke_bang(uri, token, prefix, ns)
    except Exception as e:
        # Hay gặp nhất: cầm nhầm credential. `POLARIS_CREDENTIAL` là principal
        # CHỈ ĐỌC của Trino (trino_reader) — nó không LIST_TABLES được, càng
        # không DROP được. Cái cần là principal ingest, biến riêng.
        print(f"\nKhông đọc được danh mục Polaris:\n  {str(e)[:400]}", file=sys.stderr)
        print(
            "\nĐúng biến chưa? INGEST_CATALOG_CREDENTIAL là principal INGEST "
            "(ghi được), không phải POLARIS_CREDENTIAL (chỉ đọc).",
            file=sys.stderr,
        )
        return 2
    if args.only:
        bang = [t for t in bang if t in set(args.only)]
    print(f"[catalog] {len(bang)} bảng trong {warehouse}.{ns}\n")

    mo_coi, con_file = [], []
    for t in bang:
        (con_file if so_object(s3, bucket, f"{ns}/{t}/") else mo_coi).append(t)

    for t in con_file:
        print(f"  GIỮ    {t:<38} còn file dưới {ns}/{t}/")
    if con_file and mo_coi:
        print()
    for t in mo_coi:
        print(f"  MỒ CÔI {t:<38} không còn object nào")

    if not mo_coi:
        print("\nKhông có bảng mồ côi — danh mục và storage khớp nhau.")
        return 0

    print(f"\n{len(mo_coi)} bảng mồ côi / {len(bang)} bảng.")
    if not args.apply:
        print("Chạy lại với --apply để gỡ chúng khỏi Polaris.")
        return 1

    hong = []
    for t in mo_coi:
        try:
            go_bang(uri, token, prefix, ns, t)
            print(f"  DROP   {t}")
        except Exception as e:
            hong.append((t, str(e)[:160]))
            print(f"  LỖI    {t} — {str(e)[:160]}")

    print(f"\nĐã gỡ {len(mo_coi) - len(hong)}/{len(mo_coi)} bảng.")
    if hong:
        print("Còn lỗi — xử lý xong hãy chạy lại trước khi seed-reset.")
        return 1
    print("Danh mục đã sạch. BƯỚC TIẾP: INGEST_API_KEY=<key> make seed-reset-60")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
