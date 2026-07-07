"""
Olist Medallion DAG — chạy bronze → silver → gold theo thứ tự, theo lịch.

Airflow không tự chạy Spark; nó gọi `spark-submit` trong container spark-master
qua `docker exec` (cần docker CLI + docker socket — xem Dockerfile + compose).
"""

from datetime import datetime, timedelta

from airflow import DAG # type: ignore
from airflow.operators.bash import BashOperator # type: ignore

SPARK_MASTER = "spark://spark-master:7077"
JOBS         = "/opt/spark/jobs"
PYFILES      = f"{JOBS}/spark_session.py,{JOBS}/olist/olist_comon.py"


def submit(job):
    """Sinh câu docker exec + spark-submit cho 1 job Olist."""
    return (
        f"docker exec spark-master /opt/spark/bin/spark-submit "
        f"--master {SPARK_MASTER} "
        f"--py-files {PYFILES} "
        f"{JOBS}/olist/{job}"
    )


default_args = {
    "retries":      1,                    # lỗi → thử lại 1 lần
    "retry_delay":  timedelta(minutes=2),
}

with DAG(
    dag_id="olist_medallion",
    description="Bronze → Silver → Gold cho Olist",
    start_date=datetime(2026, 1, 1),
    schedule="@hourly",                   # chạy mỗi giờ
    catchup=False,                        # không chạy bù các mốc quá khứ
    default_args=default_args,
    tags=["olist", "medallion"],
) as dag:

    bronze = BashOperator(task_id="bronze", bash_command=submit("olist_bronze.py"))
    silver = BashOperator(task_id="silver", bash_command=submit("olist_silver.py"))
    gold   = BashOperator(task_id="gold",   bash_command=submit("olist_gold.py"))

    # Data quality (Phase 7): dbt test chạy TRONG container Airflow
    # (dbt ở /opt/dbt-venv, project mount ở /opt/dbt — xem docker/airflow/Dockerfile
    # + docker-compose). TRINO_HOST=trino vì cùng network confluent.
    # "source:olist_silver+" = các test gắn với source olist + singular test phụ thuộc nó.
    dbt_test = BashOperator(
        task_id="dbt_test",
        bash_command=(
            "cd /opt/dbt && "
            "TRINO_HOST=trino DBT_PROFILES_DIR=/opt/dbt "
            "/opt/dbt-venv/bin/dbt test --select 'source:olist_silver+' --no-use-colors"
        ),
    )

    # Phụ thuộc: bronze xong → silver → gold → kiểm tra chất lượng
    bronze >> silver >> gold >> dbt_test # type: ignore
