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
# mysql/ chỉ có schema.sql (~30KB) — BẢN SINH RA từ TABLE_SPECS cho nguồn mock
# thứ hai. Đi kèm image để `mysql_load.py --check-ddl` chạy được ngay trong
# container: không có file để đối chiếu thì guard chỉ báo "chưa có" và im lặng
# mất tác dụng, đúng như trường hợp contract/ ngay dưới.
COPY mysql ./mysql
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
# Cache truy vấn có L2 DÙNG CHUNG trên Redis từ 03/08/2026 (`HDOS_REDIS_URL`), nên
# thêm worker không còn nhân số câu SQL lên theo số worker như trước — worker nào
# chạy trước thì các worker sau trúng L2. Xem `app/shared/trino_client.py`.
#
# SỐ WORKER — vì sao 8 (sửa 03/08/2026, trước là 4).
# `.60` có 16 core (đọc từ `availableProcessors` ở http://192.168.100.60:8080/v1/status).
# 4 worker nghĩa là serving chỉ với tới 4/16 core, trong khi ĐO được 24 request song
# song mất 12–21s mỗi cái mà Trino xong toàn bộ 36 câu trong 3,4s — phần chờ nằm
# trong tiến trình Python, đúng chỗ mà thêm worker gỡ được.
#
# 8 chứ không phải 16: .60 là máy DÙNG CHUNG nhiều dự án, và Trino cũng nằm trên
# chính máy này (tuy đo ra nó chỉ ăn ~0,5 core lúc cao điểm). Lấy nửa máy là mức
# gấp đôi được thông lượng mà vẫn còn chỗ cho hàng xóm.
#
# Đổi không cần build lại: đặt HDOS_WORKERS trong .env. Dạng shell (không phải
# exec) là BẮT BUỘC để ${...} được nở ra; `exec` giữ uvicorn ở PID 1 nên
# `docker stop` vẫn dừng gọn thay vì phải chờ hết timeout.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers ${HDOS_WORKERS:-8}"]
