"""
HDOS Medallion DAG — HIS Postgres (JDBC) → bronze → silver → gold, theo lịch.

Giống olist_pipeline: Airflow gọi spark-submit trong spark-master qua docker exec.
Khác: --py-files nạp hdos_common (không phải olist_comon).

Nguồn hiện tại = JDBC SELECT (batch). Khi chuyển CDC, chỉ đổi Bronze; DAG giữ nguyên.
"""

from datetime import datetime, timedelta

from airflow import DAG  # type: ignore
from airflow.operators.bash import BashOperator  # type: ignore

SPARK_MASTER = "spark://spark-master:7077"
JOBS         = "/opt/spark/jobs"
PYFILES      = f"{JOBS}/spark_session.py,{JOBS}/hdos/hdos_common.py"


def submit(job):
    return (
        f"docker exec spark-master /opt/spark/bin/spark-submit "
        f"--master {SPARK_MASTER} "
        f"--py-files {PYFILES} "
        f"{JOBS}/hdos/{job}"
    )


default_args = {
    "retries":     1,
    "retry_delay": timedelta(minutes=2),
}

with DAG(
    dag_id="hdos_medallion",
    description="HIS → Bronze → Silver → Gold cho HDOS",
    start_date=datetime(2026, 1, 1),
    schedule="@daily",                    # dữ liệu BV theo ngày; nặng hơn Olist nên @daily
    catchup=False,
    default_args=default_args,
    tags=["hdos", "medallion"],
) as dag:

    bronze = BashOperator(task_id="bronze", bash_command=submit("hdos_bronze.py"))
    silver = BashOperator(task_id="silver", bash_command=submit("hdos_silver.py"))
    gold   = BashOperator(task_id="gold",   bash_command=submit("hdos_gold.py"))

    # Data quality (Phase 7): test silver + gold HDOS sau khi build xong.
    # Chạy trong container Airflow, dbt ở /opt/dbt-venv, project mount /opt/dbt.
    dbt_test = BashOperator(
        task_id="dbt_test",
        bash_command=(
            "cd /opt/dbt && "
            "TRINO_HOST=trino DBT_PROFILES_DIR=/opt/dbt "
            "/opt/dbt-venv/bin/dbt test "
            "--select 'source:hdos_silver+' 'source:hdos_gold+' --no-use-colors"
        ),
    )

    bronze >> silver >> gold >> dbt_test  # type: ignore
