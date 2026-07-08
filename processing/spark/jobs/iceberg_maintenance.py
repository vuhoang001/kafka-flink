"""
Iceberg maintenance (Phase 8) — dọn định kỳ TOÀN BỘ catalog, chạy 1 lần/ngày.

Tại sao cần:
  - Mỗi commit Iceberg (Flink checkpoint, MERGE, createOrReplace) tạo 1 snapshot
    mới; snapshot cũ giữ nguyên data file để time-travel → storage chỉ tăng.
  - Với bảng full-replace (gold): MỖI snapshot cũ là NGUYÊN một bản copy bảng
    → sau N run, storage = N lần kích thước bảng.
  - Bảng CDC (Flink upsert): mỗi commit thêm vài file Parquet bé → nghìn file
    nhỏ, query mở file nhiều hơn đọc data.

Khác maintenance.py (demo users cũ): KHÔNG hardcode danh sách bảng — tự khám
phá mọi namespace/bảng từ catalog, nên bảng mới thêm được dọn tự động.

Mỗi bảng chạy 3 procedure (thứ tự có chủ đích — gộp file trước, expire mới
xoá được cả file bé vừa bị thay thế):
  1. rewrite_data_files  — gộp file nhỏ (~128MB/file target)
  2. rewrite_manifests   — gọn metadata (manifest bé cũng là small-file)
  3. expire_snapshots    — xoá snapshot cũ hơn RETENTION, giữ RETAIN_LAST bản
                           để còn time-travel gần đây

Config qua env (đều có default an toàn):
  MAINT_RETENTION_DAYS=7   snapshot cũ hơn số ngày này bị xoá
  MAINT_RETAIN_LAST=5      nhưng luôn giữ ít nhất chừng này snapshot/bảng
  MAINT_TARGET_FILE_MB=128 kích thước file đích khi gộp
  MAINT_MIN_INPUT_FILES=5  chỉ gộp khi có >= chừng này file nhỏ
  MAINT_EXCLUDE_NS=...     namespace bỏ qua, phân tách dấu phẩy
                           (default: schema audit của dbt --store-failures)

Bảng đang được Flink/Spark ghi song song vẫn dọn được (Iceberg optimistic
concurrency): nếu đụng commit thì procedure fail bảng đó, lần chạy sau dọn bù
— vì vậy mỗi bảng try/except riêng; job exit 1 nếu có bảng lỗi để Airflow
hiện đỏ + retry, nhưng không chết giữa chừng.

Chạy tay:
  docker exec spark-master /opt/spark/bin/spark-submit \
    --master spark://spark-master:7077 \
    --py-files /opt/spark/jobs/spark_session.py \
    /opt/spark/jobs/iceberg_maintenance.py
"""

import os
import sys
from datetime import datetime, timedelta

from spark_session import get_spark

RETENTION_DAYS  = int(os.environ.get("MAINT_RETENTION_DAYS", "7"))
RETAIN_LAST     = int(os.environ.get("MAINT_RETAIN_LAST", "5"))
TARGET_FILE_MB  = int(os.environ.get("MAINT_TARGET_FILE_MB", "128"))
MIN_INPUT_FILES = int(os.environ.get("MAINT_MIN_INPUT_FILES", "5"))
EXCLUDE_NS      = set(
    ns.strip() for ns in
    os.environ.get("MAINT_EXCLUDE_NS", "silver_dbt_test__audit").split(",")
    if ns.strip()
)


def discover_tables(spark):
    """Mọi bảng trong catalog, trừ namespace bị exclude. Trả list 'ns.table'."""
    tables = []
    for (ns,) in spark.sql("SHOW NAMESPACES IN iceberg").collect():
        if ns in EXCLUDE_NS:
            print(f"[maintenance] bỏ qua namespace {ns} (exclude)")
            continue
        for row in spark.sql(f"SHOW TABLES IN iceberg.{ns}").collect():
            tables.append(f"{ns}.{row['tableName']}")
    return tables


def maintain_table(spark, table):
    """Dọn 1 bảng. Trả True nếu cả 3 procedure OK."""
    ok = True

    try:
        r = spark.sql(f"""
            CALL iceberg.system.rewrite_data_files(
                table   => '{table}',
                options => map(
                    'min-input-files',        '{MIN_INPUT_FILES}',
                    'target-file-size-bytes', '{TARGET_FILE_MB * 1024 * 1024}'
                )
            )
        """).collect()[0]
        if r["rewritten_data_files_count"]:
            print(f"[maintenance] {table}: gộp {r['rewritten_data_files_count']} "
                  f"file nhỏ → {r['added_data_files_count']} file")
    except Exception as e:
        ok = False
        print(f"[maintenance] {table}: rewrite_data_files LỖI: {e}")

    try:
        spark.sql(f"CALL iceberg.system.rewrite_manifests(table => '{table}')")
    except Exception as e:
        ok = False
        print(f"[maintenance] {table}: rewrite_manifests LỖI: {e}")

    cutoff = (datetime.now() - timedelta(days=RETENTION_DAYS)).strftime("%Y-%m-%d %H:%M:%S")
    try:
        r = spark.sql(f"""
            CALL iceberg.system.expire_snapshots(
                table       => '{table}',
                older_than  => TIMESTAMP '{cutoff}',
                retain_last => {RETAIN_LAST}
            )
        """).collect()[0]
        if r["deleted_data_files_count"] or r["deleted_manifest_files_count"]:
            print(f"[maintenance] {table}: expire xoá {r['deleted_data_files_count']} "
                  f"data file + {r['deleted_manifest_files_count']} manifest")
    except Exception as e:
        ok = False
        print(f"[maintenance] {table}: expire_snapshots LỖI: {e}")

    return ok


def main():
    spark = get_spark("iceberg_maintenance")
    tables = discover_tables(spark)
    print(f"[maintenance] {len(tables)} bảng, retention {RETENTION_DAYS} ngày, "
          f"giữ tối thiểu {RETAIN_LAST} snapshot/bảng")

    failed = [t for t in tables if not maintain_table(spark, t)]

    print(f"[maintenance] XONG: {len(tables) - len(failed)}/{len(tables)} bảng OK"
          + (f", LỖI: {', '.join(failed)}" if failed else ""))
    spark.stop()
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
