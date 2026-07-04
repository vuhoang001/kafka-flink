"""
Olist Silver — Bronze → Silver (sạch, đúng kiểu), INCREMENTAL.

Chiến lược: watermark + MERGE (chỉ xử lý dòng mới hơn lần chạy trước).
Helper dùng chung (get_watermark/load_new/dedup_latest/upsert/write_silver) ở olist_comon.
Mỗi transform ở đây chỉ lo phần RIÊNG: cast/đổi tên/join của từng bảng.

  - Bảng row-level (orders, items, payments, reviews, customers, products, sellers):
    incremental — load_new (lọc watermark) → transform → dedup → upsert (MERGE).
  - geolocation: aggregation (avg) → KHÔNG incremental được → full-rebuild (write_silver).

Chạy:  make silver
"""

from pyspark.sql import functions as F

from spark_session import get_spark
from olist_comon import get_watermark, load_new, dedup_latest, upsert, write_silver


# ── orders: cast 5 timestamp ─────────────────────────────────────────────────
def transform_orders(spark):
    table = "iceberg.silver.olist_orders"
    bronze = load_new(spark, "iceberg.bronze.olist_orders", table)
    if bronze is None:
        return

    df = (
        bronze
        .withColumn("order_purchase_timestamp",      F.to_timestamp("order_purchase_timestamp"))
        .withColumn("order_approved_at",             F.to_timestamp("order_approved_at"))
        .withColumn("order_delivered_carrier_date",  F.to_timestamp("order_delivered_carrier_date"))
        .withColumn("order_delivered_customer_date", F.to_timestamp("order_delivered_customer_date"))
        .withColumn("order_estimated_delivery_date", F.to_timestamp("order_estimated_delivery_date"))
        .withColumn("order_status", F.lower(F.trim("order_status")))
        .select(
            "order_id", "customer_id", "order_status",
            "order_purchase_timestamp", "order_approved_at",
            "order_delivered_carrier_date", "order_delivered_customer_date",
            "order_estimated_delivery_date",
            "_ingested_at",           # giữ để tính watermark lần sau
        )
    )
    df = dedup_latest(df, ["order_id"], "_ingested_at")
    upsert(spark, df, table, ["order_id"])


# ── order_items: PK cặp (order_id, order_item_id) + cast số ───────────────────
def transform_order_items(spark):
    table = "iceberg.silver.olist_order_items"
    bronze = load_new(spark, "iceberg.bronze.olist_order_items", table)
    if bronze is None:
        return

    df = (
        bronze
        .withColumn("order_item_id",       F.col("order_item_id").cast("int"))
        .withColumn("price",               F.col("price").cast("double"))
        .withColumn("freight_value",       F.col("freight_value").cast("double"))
        .withColumn("shipping_limit_date", F.to_timestamp("shipping_limit_date"))
        .select(
            "order_id", "order_item_id", "product_id", "seller_id",
            "shipping_limit_date", "price", "freight_value",
            "_ingested_at",
        )
    )
    df = dedup_latest(df, ["order_id", "order_item_id"], "_ingested_at")
    upsert(spark, df, table, ["order_id", "order_item_id"])


# ── order_payments: PK cặp (order_id, payment_sequential) ─────────────────────
def transform_order_payments(spark):
    table = "iceberg.silver.olist_order_payments"
    bronze = load_new(spark, "iceberg.bronze.olist_order_payments", table)
    if bronze is None:
        return

    df = (
        bronze
        .withColumn("payment_sequential",   F.col("payment_sequential").cast("int"))
        .withColumn("payment_installments", F.col("payment_installments").cast("int"))
        .withColumn("payment_value",        F.col("payment_value").cast("double"))
        .withColumn("payment_type",         F.lower(F.trim("payment_type")))
        .select(
            "order_id", "payment_sequential", "payment_type",
            "payment_installments", "payment_value",
            "_ingested_at",
        )
    )
    df = dedup_latest(df, ["order_id", "payment_sequential"], "_ingested_at")
    upsert(spark, df, table, ["order_id", "payment_sequential"])


# ── order_reviews: cast score + date, dedup review_id (Olist có review_id trùng) ─
def transform_order_reviews(spark):
    table = "iceberg.silver.olist_order_reviews"
    bronze = load_new(spark, "iceberg.bronze.olist_order_reviews", table)
    if bronze is None:
        return

    df = (
        bronze
        .withColumn("review_score",            F.col("review_score").cast("int"))
        .withColumn("review_creation_date",    F.to_timestamp("review_creation_date"))
        .withColumn("review_answer_timestamp", F.to_timestamp("review_answer_timestamp"))
        .select(
            "review_id", "order_id", "review_score",
            "review_comment_title", "review_comment_message",
            "review_creation_date", "review_answer_timestamp",
            "_ingested_at",
        )
    )
    df = dedup_latest(df, ["review_id"], "_ingested_at")
    upsert(spark, df, table, ["review_id"])


# ── customers: GIỮ zip string (số 0 đầu), chuẩn hoá city/state ────────────────
def transform_customers(spark):
    table = "iceberg.silver.olist_customers"
    bronze = load_new(spark, "iceberg.bronze.olist_customers", table)
    if bronze is None:
        return

    df = (
        bronze
        .withColumn("customer_city",  F.lower(F.trim("customer_city")))
        .withColumn("customer_state", F.upper(F.trim("customer_state")))
        .select(
            "customer_id", "customer_unique_id",
            "customer_zip_code_prefix",   # để nguyên string!
            "customer_city", "customer_state",
            "_ingested_at",
        )
    )
    df = dedup_latest(df, ["customer_id"], "_ingested_at")
    upsert(spark, df, table, ["customer_id"])


# ── products: đổi tên cột SAI CHÍNH TẢ + cast số + join dịch category ─────────
def transform_products(spark):
    table = "iceberg.silver.olist_products"
    bronze = load_new(spark, "iceberg.bronze.olist_products", table)
    if bronze is None:
        return

    # chỉ lấy 2 cột cần từ bảng dịch → tránh trùng cột (_ingested_at) khi join
    trans = spark.table("iceberg.bronze.olist_category_translation") \
        .select("product_category_name", "product_category_name_english")

    df = (
        bronze
        .withColumnRenamed("product_name_lenght",       "product_name_length")
        .withColumnRenamed("product_description_lenght", "product_description_length")
        .withColumn("product_name_length",        F.col("product_name_length").cast("int"))
        .withColumn("product_description_length",  F.col("product_description_length").cast("int"))
        .withColumn("product_photos_qty",  F.col("product_photos_qty").cast("int"))
        .withColumn("product_weight_g",    F.col("product_weight_g").cast("int"))
        .withColumn("product_length_cm",   F.col("product_length_cm").cast("int"))
        .withColumn("product_height_cm",   F.col("product_height_cm").cast("int"))
        .withColumn("product_width_cm",    F.col("product_width_cm").cast("int"))
        .join(trans, on="product_category_name", how="left")
        .withColumnRenamed("product_category_name_english", "category_english")
        .select(
            "product_id",
            "product_category_name", "category_english",
            "product_name_length", "product_description_length", "product_photos_qty",
            "product_weight_g", "product_length_cm", "product_height_cm", "product_width_cm",
            "_ingested_at",
        )
    )
    df = dedup_latest(df, ["product_id"], "_ingested_at")
    upsert(spark, df, table, ["product_id"])


# ── sellers: nguồn CDC (watermark = updated_at, KHÔNG phải _ingested_at) ──────
def transform_sellers(spark):
    table = "iceberg.silver.olist_sellers"
    # Bronze CDC không có _ingested_at → watermark dùng updated_at (từ Postgres).
    bronze = load_new(spark, "iceberg.bronze.olist_sellers_cdc", table, ts_col="updated_at")
    if bronze is None:
        return

    df = (
        bronze
        .select(
            F.col("seller_id"),
            F.col("zip_code_prefix").alias("seller_zip_code_prefix"),   # zip string
            F.lower(F.trim("city")).alias("seller_city"),
            F.upper(F.trim("state")).alias("seller_state"),
            F.col("updated_at"),      # giữ để watermark
        )
    )
    df = dedup_latest(df, ["seller_id"], "updated_at")
    upsert(spark, df, table, ["seller_id"])


# ── geolocation: aggregation → full-rebuild (incremental KHÔNG hợp avg) ───────
def transform_geolocation(spark):
    df = (
        spark.table("iceberg.bronze.olist_geolocation")
        .withColumn("lat", F.col("geolocation_lat").cast("double"))
        .withColumn("lng", F.col("geolocation_lng").cast("double"))
        .groupBy("geolocation_zip_code_prefix")     # 1 dòng / zip
        .agg(
            F.avg("lat").alias("lat"),
            F.avg("lng").alias("lng"),
            F.first("geolocation_city").alias("city"),
            F.first("geolocation_state").alias("state"),
        )
    )
    write_silver(df, "geolocation")


# ── Main ─────────────────────────────────────────────────────────────────────
def main():
    spark = get_spark("olist_silver")
    spark.sql("CREATE NAMESPACE IF NOT EXISTS iceberg.silver")

    transform_orders(spark)
    transform_order_items(spark)
    transform_order_payments(spark)
    transform_order_reviews(spark)
    transform_customers(spark)
    transform_products(spark)
    transform_sellers(spark)
    transform_geolocation(spark)

    spark.stop()
    print("Silver transform xong.")


if __name__ == "__main__":
    main()
