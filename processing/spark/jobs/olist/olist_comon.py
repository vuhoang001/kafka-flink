"""Helper dùng chung cho các job Olist Spark (explore, bronze, silver)."""

from pyspark.sql import functions as F
from pyspark.sql.window import Window

DATA_FILE = "file:///opt/spark/data/olist"

FILES = {
    "olist_orders_dataset.csv":                 "orders",
    "olist_order_items_dataset.csv":            "order_items",
    "olist_order_payments_dataset.csv":         "order_payments",
    "olist_order_reviews_dataset.csv":          "order_reviews",
    "olist_customers_dataset.csv":              "customers",
    "olist_products_dataset.csv":               "products",
    # sellers KHÔNG load qua CSV batch nữa — nguồn giờ là CDC (Postgres → Debezium
    # → Kafka → Flink → bronze.olist_sellers_cdc). File CSV vẫn giữ để seed Postgres.
    "olist_geolocation_dataset.csv":            "geolocation",
    "product_category_name_translation.csv":    "category_translation",
}

CSV_OPTIONS = {
    "header":    "true",
    "multiLine": "true",   # comment review có xuống dòng
    "quote":     '"',
    "escape":    '"',      # Olist escape dấu nháy kiểu nhân đôi ""
}


def read_csv(spark, file_name):
    path = f"{DATA_FILE}/{file_name}"
    return (
        spark.read
        .options(**CSV_OPTIONS)
        .csv(path)
    )


# ── Silver helpers (incremental: watermark + MERGE) ──────────────────────────

def dedup_latest(df, keys, order_col):
    """Với mỗi nhóm `keys`, giữ đúng 1 dòng có `order_col` lớn nhất."""
    w = Window.partitionBy(*keys).orderBy(F.col(order_col).desc())
    return (
        df.withColumn("_rn", F.row_number().over(w))
        .filter(F.col("_rn") == 1)
        .drop("_rn")
    )


def get_watermark(spark, silver_table, ts_col="_ingested_at"):
    """max(ts_col) của Silver = mốc đã xử lý. None nếu bảng chưa tồn tại (lần đầu)."""
    try:
        row = spark.table(silver_table).agg(F.max(ts_col).alias("wm")).collect()[0]
        return row["wm"]
    except Exception:
        return None


def load_new(spark, bronze_table, silver_table, ts_col="_ingested_at"):
    """Đọc Bronze, chỉ giữ dòng mới hơn watermark Silver. None nếu không có gì mới.

    Dùng > (strict): Bronze batch (createOrReplace) đóng dấu MỌI dòng cùng một
    _ingested_at → nếu dùng >= thì '>= max' bắt lại cả bảng. > thì bỏ đúng những
    dòng đã xử lý. CDC (updated_at riêng từng dòng) cũng đúng với >.
    """
    bronze = spark.table(bronze_table)
    wm = get_watermark(spark, silver_table, ts_col)
    if wm is not None:
        bronze = bronze.filter(F.col(ts_col) > wm)
    if bronze.isEmpty():
        print(f"[silver] {silver_table}: không có data mới")
        return None
    return bronze


def upsert(spark, df, table, keys):
    """Lần đầu (bảng chưa có) → tạo mới. Sau đó → MERGE theo keys (hỗ trợ PK cặp)."""
    try:
        spark.table(table)
        exists = True
    except Exception:
        exists = False

    if not exists:
        df.writeTo(table).using("iceberg").create()
        print(f"[silver] {table}: tạo mới {df.count()} dòng")
        return

    df.createOrReplaceTempView("_updates")
    cond = " AND ".join(f"t.{k} = s.{k}" for k in keys)
    spark.sql(f"""
        MERGE INTO {table} t
        USING _updates s ON {cond}
        WHEN MATCHED THEN UPDATE SET *
        WHEN NOT MATCHED THEN INSERT *
    """)
    print(f"[silver] {table}: merge {df.count()} dòng mới")


def write_silver(df, short):
    """Full-rebuild (ghi đè cả bảng). Dùng cho bảng aggregation không incremental được."""
    table = f"iceberg.silver.olist_{short}"
    df.writeTo(table).using("iceberg").createOrReplace()
    print(f"[silver] {table}: {df.count()} dòng (full-rebuild)")
