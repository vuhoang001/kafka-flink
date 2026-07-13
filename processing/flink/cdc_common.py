import os 

from pyflink.common import RestartStrategies # type: ignore
from pyflink.datastream import StreamExecutionEnvironment, CheckpointingMode # type: ignore
from pyflink.table import StreamTableEnvironment # type: ignore



ICEBERG_REST_URI      = os.environ.get("ICEBERG_REST_URI", "http://iceberg-rest:8181")
MINIO_ENDPOINT        = os.environ.get("MINIO_ENDPOINT", "http://minio:9000")
AWS_ACCESS_KEY_ID     = os.environ.get("AWS_ACCESS_KEY_ID", "minio")
AWS_SECRET_ACCESS_KEY = os.environ.get("AWS_SECRET_ACCESS_KEY", "minio123")
AWS_REGION            = os.environ.get("AWS_REGION", "us-east-1")
KAFKA_BOOTSTRAP       = os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "broker:29092")
SCHEMA_REGISTRY_URL   = os.environ.get("SCHEMA_REGISTRY_URL", "http://schema-registry:8081")


def _create_catalog(t_env):
    t_env.execute_sql(f"""
        CREATE CATALOG iceberg WITH (
            'type'='iceberg',
            'catalog-type'='rest',
            'uri'='{ICEBERG_REST_URI}',
            'warehouse'='s3://{os.environ.get("MINIO_BUCKET", "warehouse")}/iceberg',
            'property-version'='1',
            's3.endpoint'='{MINIO_ENDPOINT}',
            's3.access-key'='{AWS_ACCESS_KEY_ID}',
            's3.secret-key'='{AWS_SECRET_ACCESS_KEY}',
            's3.path-style-access'='true',
            's3.region'='{AWS_REGION}'
        )
    """)
    t_env.execute_sql("CREATE DATABASE IF NOT EXISTS iceberg.bronze")


def _sink_of(cfg):
    """Bảng đích. Mặc định giữ nguyên quy ước Olist: iceberg.bronze.olist_<name>_cdc."""
    return cfg.get("sink", f"iceberg.bronze.olist_{cfg['name']}_cdc")


def _build_pipeline(t_env, stmt_set, cfg):
    name    = cfg["name"]
    columns = cfg["columns"]
    col_names = ", ".join(c.strip().split()[0] for c in columns.split(","))
    sink = _sink_of(cfg)
    ns = sink.rsplit(".", 1)[0]                       # iceberg.<namespace>
    t_env.execute_sql(f"CREATE DATABASE IF NOT EXISTS {ns}")

    # iceberg-rest BỎ QUA location của namespace → phải ép LOCATION cho TỪNG bảng
    # mới đẩy được data sang bucket riêng (xem hdos_common.table_location).
    loc = f",\n            'location' = '{cfg['location']}'" if cfg.get("location") else ""

    t_env.execute_sql(f"""
        CREATE TABLE IF NOT EXISTS {name}_source (
            {columns}
        ) WITH (
            'connector'                         = 'kafka',
            'topic'                             = '{cfg['topic']}',
            'properties.bootstrap.servers'      = '{KAFKA_BOOTSTRAP}',
            'properties.group.id'               = '{cfg['group_id']}',
            'scan.startup.mode'                 = 'earliest-offset',
            'value.format'                      = 'debezium-avro-confluent',
            'value.debezium-avro-confluent.url' = '{SCHEMA_REGISTRY_URL}'
        )
    """)

    t_env.execute_sql(f"""
        CREATE TABLE IF NOT EXISTS {sink} (
            {columns},
            PRIMARY KEY ({cfg['pk']}) NOT ENFORCED
        ) WITH (
            'format-version'       = '2',
            'write.format.default' = 'parquet',
            'write.upsert.enabled' = 'true'{loc}
        )
    """)

    stmt_set.add_insert_sql(f"""
        INSERT INTO {sink}
        SELECT {col_names}
        FROM default_catalog.default_database.{name}_source
    """)

def run_cdc(cdc_tables, pipeline_name="cdc-bronze"):
    """Điểm vào chung: dựng env + fault-tolerance + catalog, loop config, execute."""
    env = StreamExecutionEnvironment.get_execution_environment()
    env.set_parallelism(1)

    env.enable_checkpointing(60000, CheckpointingMode.EXACTLY_ONCE)
    ckpt = env.get_checkpoint_config()
    ckpt.set_min_pause_between_checkpoints(30000)
    ckpt.set_checkpoint_timeout(120000)
    ckpt.set_tolerable_checkpoint_failure_number(3)
    env.set_restart_strategy(RestartStrategies.fixed_delay_restart(3, 10000))

    t_env = StreamTableEnvironment.create(env)
    t_env.get_config().set("pipeline.name", pipeline_name)

    _create_catalog(t_env)
    stmt_set = t_env.create_statement_set()
    for cfg in cdc_tables:
        _build_pipeline(t_env, stmt_set, cfg)
    stmt_set.execute()
