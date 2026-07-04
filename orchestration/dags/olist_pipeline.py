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

    # Phụ thuộc: bronze xong → silver → gold
    bronze >> silver >> gold # type: ignore
