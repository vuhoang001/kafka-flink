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
# seed/ là BỘ DỮ LIỆU MOCK CỐ ĐỊNH (CSV) mà tools/seed_reset.py nạp lại mỗi lần
# reset. Vài trăm KB, đi kèm image để `make seed-reset` chạy được ngay trong
# container mà không phải mount thêm volume.
COPY seed ./seed
# contract/ là BẢN CHỤP hợp đồng /tables đã thống nhất với bên dựng DAG. Đi kèm
# image để `check_ingest_contract.py` chạy được ngay trong container — thiếu nó
# thì guard chỉ báo "chưa có bản chụp" và không kiểm được gì, tức là im lặng mất
# tác dụng đúng lúc cần nhất (soi một image đang chạy có lệch hợp đồng không).
COPY contract ./contract

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
