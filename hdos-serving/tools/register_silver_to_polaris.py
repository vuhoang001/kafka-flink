"""Đăng ký 12 bảng hdos_silver có sẵn vào catalog Polaris trên .66.

VÌ SAO CẦN: catalog Polaris tạo mới là RỖNG. Nó không quét bucket để tự nhận ra
bảng — file parquet + metadata nằm sẵn ở s3://hdos-warehouse/hdos_silver/ vẫn chỉ
là file cho tới khi được đăng ký. Bản đồ "bảng → metadata.json mới nhất" trước đây
nằm trong Postgres `catalogdb` ở .60; đã trích ra
`tools/catalog_snapshot_hdos_silver.json` TRƯỚC KHI gỡ postgres.

Script này KHÔNG copy dữ liệu. Nó chỉ gọi `register_table` để Polaris trỏ vào
metadata.json đang có → giữ nguyên toàn bộ lịch sử snapshot của bảng.

    ĐIỀU KIỆN: catalog phải bật `allow.external.table.location` (metadata nằm ngoài
    đường mặc định mà Polaris tự sinh). Nếu bên .66 chưa bật, register sẽ bị từ chối
    — khi đó phải nhờ họ bật, hoặc chấp nhận tạo bảng mới và ingest lại từ đầu.

Dùng:
    python tools/register_silver_to_polaris.py            # chạy thật
    python tools/register_silver_to_polaris.py --dry-run  # chỉ in ra, không gọi

Biến môi trường: giống hệt luồng ingest (INGEST_CATALOG_URI, INGEST_CATALOG_NAME,
INGEST_CATALOG_CREDENTIAL, MINIO_ENDPOINT, AWS_ACCESS_KEY_ID/SECRET).
"""

import json
import os
import pathlib
import sys

SNAPSHOT = pathlib.Path(__file__).with_name("catalog_snapshot_hdos_silver.json")


def main() -> int:
    dry_run = "--dry-run" in sys.argv

    snap = json.loads(SNAPSHOT.read_text())
    tables = snap["tables"]
    namespace = os.environ.get("INGEST_SILVER_NAMESPACE", "hdos_silver")

    print(f"{len(tables)} bảng cần đăng ký vào namespace '{namespace}'")
    if dry_run:
        for t in tables:
            print(f"  {t['table']:<24} <- {t['metadata_location']}")
        print("\n(--dry-run: chưa gọi Polaris)")
        return 0

    # Import muộn: --dry-run chạy được cả khi chưa có credential/pyiceberg.
    from pyiceberg.exceptions import NamespaceAlreadyExistsError, TableAlreadyExistsError

    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
    from app.modules.ingest.silver import _catalog_singleton

    catalog = _catalog_singleton()

    try:
        catalog.create_namespace(namespace)
        print(f"đã tạo namespace {namespace}")
    except NamespaceAlreadyExistsError:
        print(f"namespace {namespace} đã có")

    ok = skipped = failed = 0
    for t in tables:
        ident = (namespace, t["table"])
        try:
            catalog.register_table(ident, t["metadata_location"])
            print(f"  OK      {t['table']}")
            ok += 1
        except TableAlreadyExistsError:
            print(f"  BỎ QUA  {t['table']} (đã tồn tại trong Polaris)")
            skipped += 1
        except Exception as e:  # quyền, location bị chặn, metadata không đọc được…
            print(f"  LỖI     {t['table']}: {type(e).__name__}: {e}")
            failed += 1

    print(f"\nXong: {ok} đăng ký, {skipped} bỏ qua, {failed} lỗi")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
