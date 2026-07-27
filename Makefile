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

.PHONY: up down hdos-up hdos-logs trino ps register-silver seed-reset seed-reset-dry contract-check contract-update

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
# Reset dữ liệu demo về đúng bộ CSV trong hdos-serving/seed/: XOÁ SẠCH 33 bảng ở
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
