# Airflow + docker CLI — để DAG chạy được `docker exec spark-master spark-submit ...`
FROM apache/airflow:2.9.3

USER root
RUN apt-get update \
    && apt-get install -y --no-install-recommends docker.io \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

# dbt cài vào venv RIÊNG (không pip vào env Airflow — dbt và Airflow
# xung đột dependency). DAG gọi thẳng /opt/dbt-venv/bin/dbt.
RUN python -m venv /opt/dbt-venv \
    && /opt/dbt-venv/bin/pip install --no-cache-dir dbt-trino

USER airflow
