# Airflow + docker CLI — để DAG chạy được `docker exec spark-master spark-submit ...`
FROM apache/airflow:2.9.3

USER root
RUN apt-get update \
    && apt-get install -y --no-install-recommends docker.io \
    && apt-get clean && rm -rf /var/lib/apt/lists/*
USER airflow
