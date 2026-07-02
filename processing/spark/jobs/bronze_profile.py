"""
Spark Job: Bronze Profiling — khám phá cấu trúc payload TRƯỚC khi viết/sửa Silver.

Bronze là schema-on-read nên không có gì đảm bảo payload có cấu trúc gì.
Job này KHÔNG ghi data — chỉ đọc Bronze và in ra 4 thứ để quyết định logic lọc:

  1. SHAPES    : payload có bao nhiêu "hình dạng" JSON (tập key top-level),
                 mỗi dạng bao nhiêu records + 1 example để nhìn
  2. COVERAGE  : mỗi field ứng viên có mặt trong bao nhiêu % records
                 → field nào tin được, field nào cần fallback path
  3. VALUES    : distinct values của các field low-cardinality (gender, op...)
                 → biết cần LOWER/TRIM/map giá trị gì
  4. UNPARSED  : records mà TẤT CẢ field ứng viên đều NULL
                 → shape mới chưa biết, cần bổ sung path rồi chạy lại

Muốn profile field khác: thêm path vào CANDIDATE_PATHS bên dưới rồi chạy lại.

Cách chạy:
  docker exec spark-master /opt/spark/bin/spark-submit \
    --master spark://spark-master:7077 \
    --py-files /opt/spark/jobs/spark_session.py \
    /opt/spark/jobs/bronze_profile.py
"""

from pyspark.sql import functions as F

from spark_session import get_spark

# ── Config: khai field ứng viến cho từng bảng Bronze ─────────────────────────
# candidate_paths: cột Silver dự kiến → danh sách JSON path thử theo thứ tự
#                  (nhiều path = payload có nhiều dạng, coalesce dạng nào có trước)
# value_paths    : field low-cardinality muốn xem distinct values (để biết độ bẩn)

PROFILES = [
    {
        "table": "iceberg.bronze.api_users_raw",
        "candidate_paths": {
            "first_name": ["$.name.first",        "$.first_name"],
            "last_name":  ["$.name.last",         "$.last_name"],
            "gender":     ["$.gender"],
            "postcode":   ["$.location.postcode", "$.postcode"],
            "email":      ["$.email"],
            "username":   ["$.login.username",    "$.username"],
            "dob":        ["$.dob.date",          "$.dob"],
            "phone":      ["$.phone"],
        },
        "value_paths": {
            "gender": ["$.gender"],
        },
    },
    {
        "table": "iceberg.bronze.cdc_users_raw",
        "candidate_paths": {
            "id":         ["$.after.id"],
            "name":       ["$.after.name"],
            "email":      ["$.after.email"],
            "department": ["$.after.department"],
            "op":         ["$.op"],
            "ts_ms":      ["$.ts_ms"],
        },
        "value_paths": {
            "op":         ["$.op"],
            "department": ["$.after.department"],
        },
    },
]

SAMPLE_ROWS = 5    # số payload mẫu in ra đầu mỗi bảng
MAX_SHAPES = 20    # số shape tối đa in ra
MAX_VALUES = 30    # số distinct value tối đa in ra mỗi field
MAX_UNPARSED = 10  # số payload chưa parse được in ra


def header(title):
    print(f"\n{'=' * 70}\n{title}\n{'=' * 70}")


def coalesce_paths(paths):
    """Thử lần lượt các JSON path, lấy giá trị đầu tiên không NULL."""
    return F.coalesce(*[F.get_json_object("payload", p) for p in paths])


# ── 1. Shapes: payload có những "hình dạng" nào ──────────────────────────────

def profile_shapes(df, total):
    header("1. SHAPES — các hình dạng JSON đang tồn tại trong payload")

    # json_object_keys trả NULL nếu payload không phải JSON object hợp lệ
    # → NULL shape = JSON hỏng/không phải object, cũng đáng biết
    shapes = (
        df
        .withColumn("shape", F.expr("array_sort(json_object_keys(payload))"))
        .groupBy("shape")
        .agg(
            F.count("*").alias("cnt"),
            F.first("payload").alias("example"),
        )
        .orderBy(F.col("cnt").desc())
        .limit(MAX_SHAPES)
        .collect()
    )

    for row in shapes:
        keys = ", ".join(row["shape"]) if row["shape"] else "(JSON KHÔNG HỢP LỆ)"
        pct = 100.0 * row["cnt"] / total
        print(f"\n  [{row['cnt']:>6} records — {pct:5.1f}%]  keys: [{keys}]")
        print(f"  example: {row['example'][:300]}")


# ── 2. Coverage: field ứng viên có mặt trong bao nhiêu % records ─────────────

def profile_coverage(df, candidate_paths, total):
    header("2. COVERAGE — tỷ lệ có mặt của từng field ứng viên")

    aggs = [
        F.count(coalesce_paths(paths)).alias(name)
        for name, paths in candidate_paths.items()
    ]
    row = df.agg(*aggs).collect()[0]

    print(f"\n  {'field':<14} {'non-null':>10} {'coverage':>9}   paths thử")
    print(f"  {'-' * 60}")
    for name, paths in candidate_paths.items():
        cnt = row[name]
        pct = 100.0 * cnt / total if total else 0
        flag = "  <-- THIẾU NHIỀU, xem lại path?" if pct < 90 else ""
        print(f"  {name:<14} {cnt:>10} {pct:>8.1f}%   {' | '.join(paths)}{flag}")


# ── 3. Values: distinct values của field low-cardinality ─────────────────────

def profile_values(df, value_paths):
    header("3. VALUES — giá trị thực tế của các field low-cardinality")

    for name, paths in value_paths.items():
        print(f"\n  --- {name} ---")
        values = (
            df
            .select(coalesce_paths(paths).alias("v"))
            .groupBy("v")
            .count()
            .orderBy(F.col("count").desc())
            .limit(MAX_VALUES)
            .collect()
        )
        for row in values:
            # repr() để lộ khoảng trắng thừa: ' Male ' khác 'male'
            print(f"  {row['count']:>8}  {row['v']!r}")


# ── 4. Unparsed: records mà mọi field ứng viên đều NULL ──────────────────────

def profile_unparsed(df, candidate_paths, total):
    header("4. UNPARSED — records mà TẤT CẢ field ứng viên đều NULL")

    all_null = None
    for paths in candidate_paths.values():
        cond = coalesce_paths(paths).isNull()
        all_null = cond if all_null is None else (all_null & cond)

    unparsed = df.filter(all_null)
    cnt = unparsed.count()
    pct = 100.0 * cnt / total if total else 0
    print(f"\n  {cnt} / {total} records ({pct:.1f}%) không match path nào.")

    if cnt == 0:
        print("  → Các path hiện tại phủ hết data. Yên tâm viết Silver.")
        return

    print("  → Đây là shape chưa khai trong CANDIDATE_PATHS. Payload mẫu:")
    for row in unparsed.select("payload").limit(MAX_UNPARSED).collect():
        print(f"\n  {row['payload'][:300]}")


# ── Main ─────────────────────────────────────────────────────────────────────

def profile_table(spark, profile):
    table = profile["table"]
    header(f"BẢNG: {table}")

    try:
        df = spark.table(table).cache()
        total = df.count()
    except Exception as e:
        print(f"  Không đọc được bảng ({e}). Bỏ qua.")
        return

    if total == 0:
        print("  Bảng trống — chưa có gì để profile.")
        return

    print(f"  Tổng: {total} records")
    print(f"\n  {SAMPLE_ROWS} payload mẫu:")
    for row in df.select("payload").limit(SAMPLE_ROWS).collect():
        print(f"  {row['payload'][:300]}")

    profile_shapes(df, total)
    profile_coverage(df, profile["candidate_paths"], total)
    profile_values(df, profile["value_paths"])
    profile_unparsed(df, profile["candidate_paths"], total)

    df.unpersist()


def main():
    spark = get_spark("bronze_profile")

    for profile in PROFILES:
        profile_table(spark, profile)

    print("\nProfiling xong. Bước tiếp theo:")
    print("  - COVERAGE thấp → thêm fallback path vào CANDIDATE_PATHS, chạy lại")
    print("  - VALUES bẩn    → ghi rule normalize (LOWER/TRIM/map) cho Silver")
    print("  - UNPARSED > 0  → khai thêm shape, hoặc chấp nhận reject ở Silver")
    print("  - Tất cả sạch   → chốt schema, sửa silver_transform.py")

    spark.stop()


if __name__ == "__main__":
    main()
