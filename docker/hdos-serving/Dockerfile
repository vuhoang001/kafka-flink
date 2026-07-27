FROM python:3.12-slim

WORKDIR /srv/hdos

# Cài dependency trước để tận dụng layer cache khi code đổi
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
# tools/ chứa script vận hành chạy TRONG container để dùng lại đúng env + client
# của app (vd register_silver_to_polaris.py cần credential Polaris và cấu hình S3
# y hệt luồng ingest). Không có nó thì `make register-silver` không chạy được.
COPY tools ./tools

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
