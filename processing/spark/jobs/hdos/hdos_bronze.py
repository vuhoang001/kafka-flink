"""
HDOS Bronze — đọc HIS Postgres qua JDBC SELECT → iceberg.hdos_bronze.* (bucket riêng).

Raw landing: giữ nguyên kiểu từ JDBC, chỉ thêm _ingested_at + _source_table.
Config bảng/cột ở hdos_common.BRONZE_TABLES (đã strip PII, đã chọn cột cần).

Về sau bảng lớn (servicedata, patientrecord...) chuyển CDC → chỉ đổi nguồn ở đây,
Silver/Gold không đổi.

Chạy:  make hdos-bronze
"""

from pyspark.sql import functions as F

from spark_session import get_spark
from hdos_common import BRONZE_TABLES, read_pg, ensure_namespace, NS_BRONZE


def load_bronze(spark, cfg):
    df = read_pg(spark, cfg)
    df = df.withColumn("_ingested_at", F.current_timestamp())
    df = df.withColumn("_source_table", F.lit(cfg["src"]))

    table = f"{NS_BRONZE}.{cfg['short']}"
    df.writeTo(table).using("iceberg").createOrReplace()
    print(f"[bronze] {table}: {df.count()} dòng  ← public.{cfg['src']}")


def main():
    spark = get_spark("hdos_bronze")
    ensure_namespace(spark, NS_BRONZE)            # namespace HDOS ở bucket riêng

    for cfg in BRONZE_TABLES:
        load_bronze(spark, cfg)

    spark.stop()
    print("HDOS Bronze xong.")


if __name__ == "__main__":
    main()
