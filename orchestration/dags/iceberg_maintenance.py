"""
Iceberg maintenance DAG — dọn snapshot + small-file cho TOÀN BỘ catalog, 1 lần/ngày.

Tách khỏi DAG medallion (hourly) vì nhịp khác nhau: transform chạy mỗi giờ,
dọn dẹp chỉ cần mỗi ngày; và maintenance fail không được chặn pipeline data.
Giờ chạy 02:00 — né các mốc :00 của DAG hourly để giảm xác suất đụng commit
(đụng thì bảng đó fail, retry/ngày mai dọn bù — không mất gì).
"""

from datetime import datetime, timedelta

from airflow import DAG  # type: ignore
from airflow.operators.bash import BashOperator  # type: ignore

SPARK_MASTER = "spark://spark-master:7077"
JOBS         = "/opt/spark/jobs"

default_args = {
    "retries":     1,
    "retry_delay": timedelta(minutes=5),
}

with DAG(
    dag_id="iceberg_maintenance",
    description="rewrite_data_files + rewrite_manifests + expire_snapshots mọi bảng Iceberg",
    start_date=datetime(2026, 1, 1),
    schedule="0 2 * * *",                 # 02:00 hằng ngày
    catchup=False,
    default_args=default_args,
    tags=["iceberg", "maintenance"],
) as dag:

    maintenance = BashOperator(
        task_id="maintenance",
        bash_command=(
            f"docker exec spark-master /opt/spark/bin/spark-submit "
            f"--master {SPARK_MASTER} "
            f"--py-files {JOBS}/spark_session.py "
            f"{JOBS}/iceberg_maintenance.py"
        ),
    )
