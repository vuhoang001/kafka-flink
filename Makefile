# ─────────────────────────────────────────────────────────────
# Makefile — phím tắt cho luồng hdos-serving
#
# Repo đã được thu gọn: chỉ còn luồng ingest API → MinIO (hdos-raw) →
# Iceberg (hdos_silver) → Trino → hdos-serving. Spark / Kafka / Flink /
# Airflow / dbt đã gỡ (xem README).
#
# Từ 27/07/2026 gỡ nốt minio / minio-init / iceberg-rest / postgres: object
# storage VÀ catalog đều nằm trên máy .66. Stack local giờ không có trạng thái,
# chỉ còn `trino` + `hdos-serving` — tắt máy không mất gì.
#
# ⚠️ Dòng lệnh dưới mỗi target phải thụt bằng TAB thật (không phải dấu cách).
#
# Cách dùng:  make up  →  make hdos-up  →  make trino
# ─────────────────────────────────────────────────────────────

.PHONY: up down hdos-up hdos-logs trino ps register-silver seed-reset seed-reset-dry contract-check contract-update seed-reset-60 sim-60 sim-60-loop sim-up sim-logs sim-stop

# ── Hạ tầng ──
up:
	docker compose up -d trino

# Đăng ký 12 bảng hdos_silver có sẵn vào catalog Polaris trên .66.
# CHỈ CHẠY MỘT LẦN, sau khi bên .66 cấp credential be_ingest. Catalog Polaris tạo
# mới là rỗng — không tự nhận ra file đã nằm trong bucket.
register-silver:
	docker compose run --rm hdos-serving python tools/register_silver_to_polaris.py

down:
	docker compose down

ps:
	@docker compose ps

# ── HDOS Serving API ──
hdos-up:
	docker compose up -d --build hdos-serving
	@echo 'HDOS API: http://localhost:8000/docs'

hdos-logs:
	docker compose logs -f hdos-serving

# ── Bộ dữ liệu mock ──
# Reset dữ liệu demo về đúng bộ CSV trong hdos-serving/seed/: XOÁ SẠCH 56 bảng ở
# CẢ HAI TẦNG — silver (Iceberg) lẫn raw (NDJSON trên MinIO) — rồi nạp lại, mốc
# thời gian tự dịch để ngày neo = hôm nay.
#
# Xoá cả raw là CÓ CHỦ Ý: giữ raw lại thì mỗi lần reset nó phình thêm một lô
# trong khi silver chỉ có bộ mới nhất, và không ai còn phân biệt được lô nào còn
# hiệu lực. Muốn giữ nhật ký append-only: thêm --keep-raw.
#
# ⚠️ XOÁ THẬT. Xem trước bằng `make seed-reset-dry`.
# Chạy trong container đang phục vụ để gọi được API qua localhost.
seed-reset:
	docker exec hdos-serving python tools/seed_reset.py

seed-reset-dry:
	docker exec hdos-serving python tools/seed_reset.py --dry-run

# ── Bộ dữ liệu mock TRÊN MÁY .60 (chạy TỪ ĐÂY, không cần SSH) ────────────────
#
# Khác 2 target trên: chúng `docker exec` vào container LOCAL, còn 3 target này
# chạy script bằng venv của máy này rồi trỏ mạng sang .60 — đúng như seed_reset
# vốn được thiết kế (mặc định TRINO_HOST của nó đã là 192.168.100.60).
#
# BẮT BUỘC truyền INGEST_API_KEY: .60 bật khoá nên POST thiếu key là 401. Key chỉ
# nằm trong .env TRÊN .60, không có trong repo:
#
#     INGEST_API_KEY=<key> make seed-reset-60
#     INGEST_API_KEY=<key> make sim-60
#
# BA CHỖ PHẢI ĐÈ BIẾN, đừng bỏ (đã mất công lần ra):
#  · SIM_TRINO_HOST — simulator ĐỌC Trino để biết giường nào đang có người trước
#    khi gán giường mới. Thiếu biến này nó trỏ `localhost`, không thấy gì, rồi lùi
#    về "chỉ tránh giường bận theo seed CSV" — và gán TRÙNG giường với dữ liệu đã
#    có trên .60. Đúng lỗi đã làm 55 sự kiện giường chen nhau trên 38 giường và
#    card "BN nội trú" vượt tổng số giường (sửa 30/07/2026). Nó có in cảnh báo khi
#    phải lùi — đọc log, đừng bỏ qua.
#  · MINIO_ENDPOINT — .env ghi `http://minio:9000`, đó là tên DNS trong mạng
#    docker; chạy ngoài host thì không phân giải được và bước xoá raw ném
#    NameResolutionError giữa chừng.
#  · AWS_ACCESS_KEY_ID/SECRET — cặp AWS_* trong .env là của MinIO LOCAL, gửi sang
#    .66 trả InvalidAccessKeyId. Cặp dùng được với .66 là POLARIS_S3_KEY/SECRET.
S60_ENV = set -a; . ./.env; set +a; \
	export MINIO_ENDPOINT=$${POLARIS_S3_ENDPOINT}; \
	export AWS_ACCESS_KEY_ID=$${POLARIS_S3_KEY}; \
	export AWS_SECRET_ACCESS_KEY=$${POLARIS_S3_SECRET};
S60_PY  = hdos-serving/.venv/bin/python hdos-serving/tools
S60_HOST = 192.168.100.60
S60_URL = http://$(S60_HOST):8000

seed-reset-60:
	@test -n "$(INGEST_API_KEY)" || { echo 'Thiếu INGEST_API_KEY — xem chú thích trong Makefile'; exit 1; }
	@$(S60_ENV) $(S60_PY)/seed_reset.py --base-url $(S60_URL)

# Đổ nhanh một mẻ nghiệp vụ "hôm nay" lên 14 bảng fact. SIM_BURST đổi số nhịp.
sim-60:
	@test -n "$(INGEST_API_KEY)" || { echo 'Thiếu INGEST_API_KEY — xem chú thích trong Makefile'; exit 1; }
	@cd hdos-serving && SIM_API_BASE=$(S60_URL) SIM_TRINO_HOST=$(S60_HOST) \
		.venv/bin/python tools/simulator.py --burst $${SIM_BURST:-300}

# KIỂM LIÊN THÔNG sau khi bơm — chạy ngay sau `sim-60`.
#
# Simulator nay sinh theo NHÂN QUẢ (lượt khám → chỉ định CLS → nhập viện → mổ →
# tiền → hồ sơ BHYT). Bộ kiểm này chứng minh các mối nối đó không đứt: mỗi đợt nội
# trú truy được về lượt khám đã chốt nhập viện, mỗi đồng doanh thu ứng với một dịch
# vụ đã làm, không bệnh nhân nào ở hai chỗ cùng lúc. Không có nó thì "dữ liệu liên
# thông" chỉ là lời hứa — đúng bài học của `seed_check.py` với bộ seed.
sim-check-60:
	@cd hdos-serving && SIM_TRINO_HOST=$(S60_HOST) .venv/bin/python tools/sim_check.py

# ── Simulator CHẠY NỀN NGÀY QUA NGÀY (container `hdos-sim`) ──────────────────
#
# Khác hẳn `sim-60-loop` ngay dưới: cái đó chạy trên MÁY BẠN, đóng terminal là
# dữ liệu ngừng chảy. `sim-up` dựng container ngay cạnh serving, `restart:
# unless-stopped`, tự dựng lại tiến trình mỗi nửa đêm để ngày nào cũng có dữ liệu
# của ngày đó (xem tools/sim_daily.sh và khối `hdos-sim` trong docker-compose).
#
# Chạy TRÊN .60 (nơi có docker-compose + .env chứa INGEST_API_KEY), không phải
# chạy từ máy trạm.
sim-up:
	docker compose up -d --build hdos-sim
	@echo 'Theo dõi: make sim-logs'

sim-logs:
	docker compose logs -f --tail=50 hdos-sim

# Tạm ngừng bơm dữ liệu mock (container còn đó, `docker start hdos-sim` là chạy lại).
sim-stop:
	docker compose stop hdos-sim

# Vòng lặp realtime — chạy nền cho tới khi Ctrl+C.
sim-60-loop:
	@test -n "$(INGEST_API_KEY)" || { echo 'Thiếu INGEST_API_KEY — xem chú thích trong Makefile'; exit 1; }
	@cd hdos-serving && SIM_API_BASE=$(S60_URL) SIM_TRINO_HOST=$(S60_HOST) \
		.venv/bin/python tools/simulator.py

# HỢP ĐỒNG INGEST với bên dựng DAG — CHẠY TRƯỚC KHI MERGE mọi thay đổi ở
# schemas.py / silver.py / ingest/router.py.
#
# Bên kia đọc /api/v1/ingest/tables lúc CHẠY (key · key_parts · fields) nên bảng
# mới của ta tự chảy sang họ mà không ai sửa DAG. Đổi lại ta cam kết: khai đủ 2
# chỗ, giữ 3 trường đó, và BÁO TRƯỚC khi đổi tên/xoá cột. Guard này biến cam kết
# thành thứ máy kiểm được — thêm cột thì cho qua, đổi tên/xoá thì chặn.
contract-check:
	cd hdos-serving && python tools/check_ingest_contract.py

# CHỈ chạy sau khi đã báo bên DAG và họ xác nhận. Commit cả code lẫn bản chụp.
contract-update:
	cd hdos-serving && python tools/check_ingest_contract.py --update

# Mở Trino CLI tương tác (bảng đẹp, có header). Thoát: quit
# -e LANG/LC_ALL=C.UTF-8: locale trong container mặc định là ASCII → Trino CLI
# escape mọi byte ≥0x80 thành <XX> (vd chữ "Đ" ra <C4><90>). Ép UTF-8 để render
# tiếng Việt đúng. (Dữ liệu vẫn luôn đúng UTF-8, đây chỉ là hiển thị của CLI.)
trino:
	docker exec -it -e LANG=C.UTF-8 -e LC_ALL=C.UTF-8 trino trino
