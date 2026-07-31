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

# 4 worker, KHÔNG phải mặc định 1 (sửa 31/07/2026). Mọi handler của app là `def`
# đồng bộ (253 cái, không có `async def`), nên FastAPI đẩy chúng vào threadpool và
# một tiến trình phải gánh cả GIL lẫn việc parse JSON trả về từ Trino. Đo trên .60:
# 8 request song song mất 3.8–4.1s mỗi cái trong khi chạy một mình chỉ 1.0s — còn
# chính 8 câu SQL đó gửi thẳng vào Trino vẫn giữ 0.22–0.32s. Nghẽn nằm ở tiến
# trình serving, không ở Trino.
#
# Cache truy vấn là THEO TIẾN TRÌNH (`app/shared/trino_client.py`), nên mỗi worker
# giữ bản riêng: một câu SQL bị chạy nhiều nhất 4 lần mỗi TTL thay vì 1. Đánh đổi
# có chủ ý — vẫn ít hơn hai bậc so với trước, mà không phải kéo thêm Redis vào
# compose. Muốn dùng chung một cache thì mới cần tới đó.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]
