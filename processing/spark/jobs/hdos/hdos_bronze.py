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
from hdos_common import (
    BRONZE_TABLES, read_pg, ensure_namespace, create_table, table_location, NS_BRONZE,
)


def load_bronze(spark, cfg):
    df = read_pg(spark, cfg)
    df = df.withColumn("_ingested_at", F.current_timestamp())
    df = df.withColumn("_source_table", F.lit(cfg["src"]))

    # Ghi qua SQL để đặt được LOCATION (bucket HDOS) — writeTo không ép location được.
    view = f"_src_{cfg['short']}"
    df.createOrReplaceTempView(view)
    table = f"{NS_BRONZE}.{cfg['short']}"
    create_table(spark, table, f"SELECT * FROM {view}", table_location(NS_BRONZE, cfg["short"]))
    print(f"[bronze] {table}  ← public.{cfg['src']}")


def main():
    spark = get_spark("hdos_bronze")
    ensure_namespace(spark, NS_BRONZE)            # namespace HDOS ở bucket riêng

    for cfg in BRONZE_TABLES:
        load_bronze(spark, cfg)

    spark.stop()
    print("HDOS Bronze xong.")


if __name__ == "__main__":
    main()
