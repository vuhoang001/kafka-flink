"""
Flink Streaming Job — ghi Kafka vào Bronze layer.

Catalog : Iceberg REST catalog (iceberg-rest:8181)
Storage : MinIO s3://warehouse/ (S3FileIO từ iceberg-aws-bundle)

Hai pipeline với hai chiến lược schema KHÁC NHAU — có chủ đích:

1. API (users_created) — schema-on-read:
   JSON tự do từ REST API, không kiểm soát được producer → KHÔNG parse.
   Cả message giữ nguyên trong cột `payload`, Silver (Spark) mới định nghĩa
   schema. Đổi lại: không bao giờ mất data, nhưng phải viết code phòng thủ
   ở Silver.

2. CDC (postgres.public.users) — schema-on-write qua Avro + Schema Registry:
   Postgres đã có schema cứng ở nguồn. Debezium tự sinh Avro schema từ cấu
   trúc bảng và đăng ký vào Schema Registry (AvroConverter). Flink giải mã
   bằng format `debezium-avro-confluent`: envelope before/after/op được
   format xử lý thành changelog stream → upsert thẳng vào Iceberg theo PK.
   Bronze CDC vì thế là MIRROR của bảng Postgres (không phải log raw event
   như trước) — lịch sử thay đổi vẫn xem được qua Iceberg snapshot/time-travel.

Pipeline:
  Kafka [users_created]         → iceberg.bronze.api_users_raw  (append, raw)
  Kafka [postgres.public.users] → iceberg.bronze.cdc_users      (upsert theo id)

Cách chạy:
  docker exec flink-jobmanager flink run -d -py /opt/flink/jobs/user_processor.py
"""

import os

from pyflink.datastream import StreamExecutionEnvironment
from pyflink.table import StreamTableEnvironment

ICEBERG_REST_URI       = os.environ.get("ICEBERG_REST_URI", "http://iceberg-rest:8181")
MINIO_ENDPOINT         = os.environ.get("MINIO_ENDPOINT", "http://minio:9000")
AWS_ACCESS_KEY_ID      = os.environ.get("AWS_ACCESS_KEY_ID", "minio")
AWS_SECRET_ACCESS_KEY  = os.environ.get("AWS_SECRET_ACCESS_KEY", "minio123")
AWS_REGION             = os.environ.get("AWS_REGION", "us-east-1")
KAFKA_BOOTSTRAP        = os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "broker:29092")
SCHEMA_REGISTRY_URL    = os.environ.get("SCHEMA_REGISTRY_URL", "http://schema-registry:8081")


def create_catalog(t_env):
    t_env.execute_sql(f"""
        CREATE CATALOG iceberg WITH (
            'type'                 = 'iceberg',
            'catalog-type'         = 'rest',
            'uri'                  = '{ICEBERG_REST_URI}',
            'io-impl'              = 'org.apache.iceberg.aws.s3.S3FileIO',
            's3.endpoint'          = '{MINIO_ENDPOINT}',
            's3.access-key-id'     = '{AWS_ACCESS_KEY_ID}',
            's3.secret-access-key' = '{AWS_SECRET_ACCESS_KEY}',
            's3.path-style-access' = 'true',
            'client.region'        = '{AWS_REGION}'
        )
    """)
    t_env.execute_sql("CREATE DATABASE IF NOT EXISTS iceberg.bronze")


def add_api_pipeline(t_env, stmt_set):
    """users_created (JSON tự do) → Bronze raw, schema-on-read."""
    # Source: 'format' = 'raw' → cả message thành 1 cột STRING, không parse.
    # Các cột METADATA VIRTUAL do Kafka connector cung cấp, không nằm trong message.
    t_env.execute_sql(f"""
        CREATE TABLE IF NOT EXISTS api_source (
            payload         STRING,
            kafka_topic     STRING           METADATA FROM 'topic'     VIRTUAL,
            kafka_partition INT              METADATA FROM 'partition' VIRTUAL,
            kafka_offset    BIGINT           METADATA FROM 'offset'    VIRTUAL,
            kafka_ts        TIMESTAMP_LTZ(3) METADATA FROM 'timestamp' VIRTUAL
        ) WITH (
            'connector'                    = 'kafka',
            'topic'                        = 'users_created',
            'properties.bootstrap.servers' = '{KAFKA_BOOTSTRAP}',
            'properties.group.id'          = 'flink-api-group',
            'scan.startup.mode'            = 'earliest-offset',
            'format'                       = 'raw'
        )
    """)

    t_env.execute_sql("""
        CREATE TABLE IF NOT EXISTS iceberg.bronze.api_users_raw (
            payload         STRING,
            kafka_topic     STRING,
            kafka_partition INT,
            kafka_offset    BIGINT,
            kafka_ts        TIMESTAMP(3),
            ingested_at     TIMESTAMP(3)
        ) WITH (
            'format-version'       = '2',
            'write.format.default' = 'parquet'
        )
    """)

    # Không WHERE, không transform — Bronze nhận tất cả, kể cả message "lạ".
    # Lọc là việc của Silver.
    stmt_set.add_insert_sql("""
        INSERT INTO iceberg.bronze.api_users_raw
        SELECT
            payload,
            kafka_topic,
            kafka_partition,
            kafka_offset,
            CAST(kafka_ts AS TIMESTAMP(3)),
            CURRENT_TIMESTAMP
        FROM default_catalog.default_database.api_source
    """)


def add_cdc_pipeline(t_env, stmt_set):
    """postgres.public.users (Avro + Schema Registry) → Bronze mirror, upsert."""
    # Format 'debezium-avro-confluent' tự lấy writer schema từ Schema Registry
    # để giải mã, và tự diễn giải envelope before/after/op thành changelog:
    # op=c/r → INSERT, op=u → UPDATE_BEFORE+UPDATE_AFTER, op=d → DELETE.
    # Chỉ cần khai các cột business — khớp tên cột của bảng Postgres.
    t_env.execute_sql(f"""
        CREATE TABLE IF NOT EXISTS cdc_source (
            id              INT,
            name            STRING,
            email           STRING,
            department      STRING,
            kafka_ts        TIMESTAMP_LTZ(3) METADATA FROM 'timestamp' VIRTUAL
        ) WITH (
            'connector'                          = 'kafka',
            'topic'                              = 'postgres.public.users',
            'properties.bootstrap.servers'       = '{KAFKA_BOOTSTRAP}',
            'properties.group.id'                = 'flink-cdc-group',
            'scan.startup.mode'                  = 'earliest-offset',
            'value.format'                       = 'debezium-avro-confluent',
            'value.debezium-avro-confluent.url'  = '{SCHEMA_REGISTRY_URL}'
        )
    """)

    # Sink upsert theo PK — Bronze CDC là mirror của Postgres.
    # ingested_at lấy từ Kafka record timestamp (thời điểm Debezium produce),
    # deterministic per-record nên an toàn với changelog stream
    # (CURRENT_TIMESTAMP trên update stream sẽ không deterministic).
    t_env.execute_sql("""
        CREATE TABLE IF NOT EXISTS iceberg.bronze.cdc_users (
            id          INT,
            name        STRING,
            email       STRING,
            department  STRING,
            ingested_at TIMESTAMP(3),
            PRIMARY KEY (id) NOT ENFORCED
        ) WITH (
            'format-version'        = '2',
            'write.format.default'  = 'parquet',
            'write.upsert.enabled'  = 'true'
        )
    """)

    stmt_set.add_insert_sql("""
        INSERT INTO iceberg.bronze.cdc_users
        SELECT
            id,
            name,
            email,
            department,
            CAST(kafka_ts AS TIMESTAMP(3))
        FROM default_catalog.default_database.cdc_source
    """)


def main():
    env = StreamExecutionEnvironment.get_execution_environment()
    env.set_parallelism(1)
    env.enable_checkpointing(30000)

    t_env = StreamTableEnvironment.create(env)
    create_catalog(t_env)

    stmt_set = t_env.create_statement_set()
    add_api_pipeline(t_env, stmt_set)
    add_cdc_pipeline(t_env, stmt_set)
    stmt_set.execute()


if __name__ == "__main__":
    main()
