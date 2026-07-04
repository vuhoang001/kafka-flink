r"""
Olist Gold — Silver → Star Schema (Kimball) + marts.

Thay vì mart rời rạc, tầng Gold dựng mô hình chiều:

    dim_customers   dim_products   dim_sellers   dim_date
           \             |            /            /
            \            |           /            /
             +──────  fact_order_items  ─────────+     (grain: 1 item)
                    fact_orders    (grain: 1 đơn — đã tính delivery_days, is_late)
                    fact_payments  (grain: 1 payment)
                    fact_reviews   (grain: 1 review)

- DIM  = mô tả "ai/cái gì/ở đâu/khi nào" — bê từ Silver (đã sạch).
- FACT = số đo + khoá ngoại trỏ dim. fact_orders tính sẵn delivery_days/is_late
         → mart bên trên chỉ còn group, không phải tính lại.
- MART = lớp phục vụ mỏng, join fact + dim trả lời câu hỏi business.

Tất cả full-rebuild: CREATE OR REPLACE TABLE ... AS SELECT (atomic).
Thứ tự build: dim → fact → mart (mart phụ thuộc fact+dim đã có).

Chạy:  make gold
"""

from spark_session import get_spark


# ══ DIMENSIONS ═══════════════════════════════════════════════════════════════
DIMS = {
    # Khách — grain = customer_id (theo đơn). customer_unique_id = người thật.
    "dim_customers": """
        SELECT
            customer_id,
            customer_unique_id,
            customer_zip_code_prefix AS zip_code_prefix,
            customer_city            AS city,
            customer_state           AS state
        FROM iceberg.silver.olist_customers
    """,

    # Sản phẩm — đã có category_english từ Silver.
    "dim_products": """
        SELECT
            product_id,
            product_category_name AS category_pt,
            category_english,
            product_weight_g,
            product_length_cm, product_height_cm, product_width_cm
        FROM iceberg.silver.olist_products
    """,

    # Người bán.
    "dim_sellers": """
        SELECT
            seller_id,
            seller_zip_code_prefix AS zip_code_prefix,
            seller_city            AS city,
            seller_state           AS state
        FROM iceberg.silver.olist_sellers
    """,

    # Chiều thời gian — sinh 1 dòng/ngày trong dải ngày đặt hàng.
    # Có sẵn year/month/quarter/weekday → group "theo tháng/quý/thứ" khỏi tính lại.
    "dim_date": """
        WITH bounds AS (
            SELECT min(date(order_purchase_timestamp)) AS d0,
                   max(date(order_purchase_timestamp)) AS d1
            FROM iceberg.silver.olist_orders
        ),
        days AS (
            SELECT explode(sequence(d0, d1, interval 1 day)) AS date_key
            FROM bounds
        )
        SELECT
            date_key,
            year(date_key)             AS year,
            month(date_key)            AS month,
            day(date_key)              AS day,
            quarter(date_key)          AS quarter,
            date_format(date_key,'EEEE') AS weekday_name,
            dayofweek(date_key)        AS weekday_num,
            weekofyear(date_key)       AS week_of_year
        FROM days
    """,
}


# ══ FACTS ════════════════════════════════════════════════════════════════════
FACTS = {
    # Đơn hàng — grain: 1 đơn. Tính SẴN delivery_days / delay_days / is_late
    # + order_value (gộp từ items) → mọi mart về sau khỏi tính lại.
    "fact_orders": """
        SELECT
            o.order_id,
            o.customer_id,                                  -- FK dim_customers
            date(o.order_purchase_timestamp) AS order_date, -- FK dim_date
            o.order_status,
            o.order_purchase_timestamp,
            o.order_delivered_customer_date,
            o.order_estimated_delivery_date,
            datediff(o.order_delivered_customer_date, o.order_purchase_timestamp)     AS delivery_days,
            datediff(o.order_estimated_delivery_date, o.order_purchase_timestamp)     AS estimated_days,
            datediff(o.order_delivered_customer_date, o.order_estimated_delivery_date) AS delay_days,
            (o.order_delivered_customer_date > o.order_estimated_delivery_date)        AS is_late,
            i.order_value,
            i.freight_value,
            i.item_count
        FROM iceberg.silver.olist_orders o
        LEFT JOIN (
            SELECT order_id,
                   round(sum(price), 2)         AS order_value,
                   round(sum(freight_value), 2) AS freight_value,
                   count(*)                      AS item_count
            FROM iceberg.silver.olist_order_items
            GROUP BY order_id
        ) i ON o.order_id = i.order_id
    """,

    # Item — grain: 1 dòng hàng. Bảng fact trung tâm, mang khoá tới product/seller
    # + kéo customer_id, order_date từ orders để join dim tiện.
    "fact_order_items": """
        SELECT
            i.order_id,
            i.order_item_id,
            i.product_id,                                   -- FK dim_products
            i.seller_id,                                    -- FK dim_sellers
            o.customer_id,                                  -- FK dim_customers
            date(o.order_purchase_timestamp) AS order_date, -- FK dim_date
            i.price,
            i.freight_value
        FROM iceberg.silver.olist_order_items i
        JOIN iceberg.silver.olist_orders o ON i.order_id = o.order_id
    """,

    # Thanh toán — grain: 1 payment.
    "fact_payments": """
        SELECT order_id, payment_sequential, payment_type,
               payment_installments, payment_value
        FROM iceberg.silver.olist_order_payments
    """,

    # Review — grain: 1 review.
    "fact_reviews": """
        SELECT
            review_id, order_id, review_score,
            review_creation_date,
            (review_comment_message IS NOT NULL) AS has_comment
        FROM iceberg.silver.olist_order_reviews
    """,
}


# ══ MARTS (lớp phục vụ — mỏng, join fact + dim) ══════════════════════════════
MARTS = {
    # Doanh thu theo ngày (dùng dim_date).
    "mart_revenue_daily": """
        SELECT
            d.date_key AS order_date, d.year, d.month,
            count(DISTINCT f.order_id) AS total_orders,
            count(*)                   AS total_items,
            round(sum(f.price), 2)     AS revenue
        FROM iceberg.gold.fact_order_items f
        JOIN iceberg.gold.dim_date d ON f.order_date = d.date_key
        GROUP BY d.date_key, d.year, d.month
        ORDER BY d.date_key
    """,

    # Doanh thu + số khách theo bang.
    "mart_revenue_by_state": """
        SELECT
            c.state,
            count(DISTINCT f.order_id)           AS total_orders,
            count(DISTINCT c.customer_unique_id) AS unique_customers,
            round(sum(f.price), 2)               AS revenue
        FROM iceberg.gold.fact_order_items f
        JOIN iceberg.gold.dim_customers c ON f.customer_id = c.customer_id
        GROUP BY c.state
        ORDER BY revenue DESC
    """,

    # Giao hàng theo bang — fact_orders đã có delivery_days/is_late → mart ngắn.
    "mart_delivery_by_state": """
        SELECT
            c.state,
            count(*)                          AS delivered_orders,
            round(avg(fo.delivery_days), 1)   AS avg_delivery_days,
            round(100.0 * sum(CASE WHEN fo.is_late THEN 1 ELSE 0 END) / count(*), 1) AS pct_late
        FROM iceberg.gold.fact_orders fo
        JOIN iceberg.gold.dim_customers c ON fo.customer_id = c.customer_id
        WHERE fo.delivery_days IS NOT NULL
        GROUP BY c.state
        ORDER BY pct_late DESC
    """,

    # Review vs độ trễ giao — join 2 fact (reviews + orders).
    "mart_review_vs_delivery": """
        SELECT
            r.review_score,
            count(*)                        AS num_orders,
            round(avg(fo.delivery_days), 1) AS avg_delivery_days,
            round(avg(fo.delay_days), 1)    AS avg_delay_days,
            round(100.0 * sum(CASE WHEN fo.is_late THEN 1 ELSE 0 END) / count(*), 1) AS pct_late
        FROM iceberg.gold.fact_reviews r
        JOIN iceberg.gold.fact_orders fo ON r.order_id = fo.order_id
        WHERE fo.delivery_days IS NOT NULL
        GROUP BY r.review_score
        ORDER BY r.review_score
    """,

    # Doanh thu theo category (dùng dim_products).
    "mart_category_revenue": """
        SELECT
            coalesce(p.category_english, 'unknown') AS category,
            count(DISTINCT f.order_id) AS num_orders,
            count(*)                   AS total_items,
            round(sum(f.price), 2)     AS revenue,
            round(avg(f.price), 2)     AS avg_price
        FROM iceberg.gold.fact_order_items f
        JOIN iceberg.gold.dim_products p ON f.product_id = p.product_id
        GROUP BY coalesce(p.category_english, 'unknown')
        ORDER BY revenue DESC
    """,
}


def build(spark, table, sql):
    full = f"iceberg.gold.{table}"
    spark.sql(f"CREATE OR REPLACE TABLE {full} USING iceberg AS {sql}")
    print(f"[gold] {full}: {spark.table(full).count()} dòng")


def main():
    spark = get_spark("olist_gold")
    spark.sql("CREATE NAMESPACE IF NOT EXISTS iceberg.gold")

    print("── DIMENSIONS ──")
    for t, sql in DIMS.items():
        build(spark, t, sql)

    print("── FACTS ──")
    for t, sql in FACTS.items():
        build(spark, t, sql)

    print("── MARTS ──")
    for t, sql in MARTS.items():
        build(spark, t, sql)

    spark.stop()
    print("Gold (star schema) xong.")


if __name__ == "__main__":
    main()
