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

.PHONY: up down hdos-up hdos-logs trino ps register-silver silver-check-60 silver-recover-60 seed-reset seed-reset-dry contract-check contract-update seed-reset-60 sim-60 sim-60-loop sim-up sim-logs sim-stop mysql-up mysql-down mysql-load mysql-check mysql-cli mysql-ddl mysql-ddl-check mysql-cdc-check seed-reset-mysql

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

# ── NGUỒN MOCK THỨ HAI: database MySQL (đóng vai hệ nguồn HIS) ───────────────
#
# Cùng bộ 63 bảng như seed/*.csv, chỉ khác nơi cất giữ: ở đây có schema, có kiểu,
# có khoá chính. Dùng khi cần thử đường "lấy dữ liệu TỪ DATABASE" thay vì từ file.
#
# Đường đi thường gặp:
#     make mysql-up          # dựng container (schema tự tạo lúc khởi tạo)
#     make mysql-load        # đổ 63 bảng từ seed/*.csv vào MySQL
#     make mysql-check       # chứng minh MySQL và CSV ra CÙNG một payload
#     make seed-reset-mysql  # reset silver+raw, lần này ĐỌC TỪ MYSQL
#
# ⚠️ Không có volume: `docker compose down` là mất dữ liệu trong MySQL. Không sao
# — `make mysql-load` dựng lại đủ trong một lệnh. Thứ được commit vẫn là CSV.
# Chi tiết: hdos-serving/mysql/README.md
mysql-up:
	docker compose up -d hdos-mysql
	@echo 'MySQL nguồn: localhost:$${MYSQL_SOURCE_PORT:-3307}  (db hdos_source, user hdos)'

mysql-down:
	docker compose rm -sf hdos-mysql

# Chạy TRONG container serving: ở đó có sẵn driver, bộ seed và biến MYSQL_SOURCE_*
# trỏ đúng tên service trong mạng docker.
mysql-load:
	docker exec hdos-serving python tools/mysql_load.py

# ĐỐI CHIẾU hai nguồn — đọc cả CSV lẫn MySQL qua đúng đường ống của seed_reset rồi
# so từng ô của payload cuối. Chạy sau khi sửa CSV hoặc sửa tay trong MySQL.
mysql-check:
	docker exec hdos-serving python tools/mysql_load.py --check

# `--default-character-set=utf8mb4` KHÔNG được bỏ: client mysql trong image mặc
# định latin1, gõ một câu UPDATE có dấu tiếng Việt là dữ liệu vào bảng thành
# "Sá»¬A" — hỏng im lặng, chỉ lộ ra khi soi màn hình. (Driver PyMySQL của
# mysql_source.py đã đặt utf8mb4 nên đường nạp bằng tool không dính.)
mysql-cli:
	docker exec -it hdos-mysql mysql --default-character-set=utf8mb4 -u$${MYSQL_SOURCE_USER:-hdos} -p$${MYSQL_SOURCE_PASSWORD:-hdos} $${MYSQL_SOURCE_DB:-hdos_source}

# Sinh lại hdos-serving/mysql/schema.sql từ TABLE_SPECS. Chạy khi thêm/sửa cột ở
# silver.TABLE_SPECS, rồi COMMIT file đó (docker-compose mount nó vào initdb).
mysql-ddl:
	docker exec hdos-serving python tools/mysql_load.py --emit-ddl
	docker cp hdos-serving:/srv/hdos/mysql/schema.sql hdos-serving/mysql/schema.sql
	@echo 'Đã sinh lại hdos-serving/mysql/schema.sql — nhớ commit.'

mysql-ddl-check:
	docker exec hdos-serving python tools/mysql_load.py --check-ddl

# ĐỌC TRẠNG THÁI CDC — cái mà partner cần trước khi cắm connector, và cái phải
# soi lại mỗi khi container hdos-mysql được dựng lại. In ra ba nhóm: tham số
# binlog, quyền của user, vị trí GTID hiện tại.
#
# `gtid_executed` là số cần đưa cho partner khi họ hỏi "bắt đầu từ đâu". Nó CHẠY
# TIẾN theo mỗi giao dịch, nên hai lần chạy ra hai giá trị khác nhau là ĐÚNG —
# đứng im mới là dấu hiệu binlog không ghi.
mysql-cdc-check:
	@docker exec hdos-mysql mysql -u$${MYSQL_SOURCE_USER:-hdos} -p$${MYSQL_SOURCE_PASSWORD:-hdos} \
	  -e "SELECT @@log_bin AS log_bin, @@binlog_format AS fmt, @@binlog_row_image AS row_image, \
	             @@gtid_mode AS gtid, @@enforce_gtid_consistency AS enforce_gtid, \
	             @@server_id AS server_id, @@binlog_expire_logs_seconds AS giu_bao_lau_giay\G \
	      SHOW GRANTS FOR '$${MYSQL_SOURCE_USER:-hdos}'@'%'; \
	      SHOW BINARY LOG STATUS; SHOW BINARY LOGS;" 2>&1 | grep -v 'password on the command line'
	@echo '--- cần thấy: log_bin=1 · fmt=ROW · row_image=FULL · gtid=ON · có REPLICATION SLAVE ---'

# Như `seed-reset` nhưng ĐỌC TỪ MYSQL thay vì CSV. Vẫn xoá thật cả raw lẫn silver.
seed-reset-mysql:
	docker exec hdos-serving python tools/seed_reset.py --source mysql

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

# CHẨN ĐOÁN storage silver — chạy CÁI NÀY TRƯỚC khi nghi ngờ seed sai.
#
# `seed-reset-60` giả định catalog và bucket còn khớp nhau. Ngày 14/08/2026 chúng
# lệch: bucket `hdos-warehouse` trên .66 bị xoá trong khi Polaris vẫn giữ 63 bảng
# trỏ vào đó, nên MỌI truy vấn silver chết ở tầng S3 và `seed-reset-60` cũng chết
# theo (bước DELETE của nó cũng phải nạp metadata). Target này in ra danh mục vs
# storage; `silver-recover-60` dựng lại bucket và gỡ bảng mồ côi để ingest tạo lại.
#
# Cần INGEST_CATALOG_CREDENTIAL (chỉ có trong .env TRÊN .60, không có trong repo):
#     INGEST_CATALOG_CREDENTIAL=<id:secret> make silver-check-60
silver-check-60:
	@test -n "$(INGEST_CATALOG_CREDENTIAL)" || { echo 'Thiếu INGEST_CATALOG_CREDENTIAL — xem chú thích trong Makefile'; exit 1; }
	@$(S60_ENV) $(S60_PY)/silver_recover.py

silver-recover-60:
	@test -n "$(INGEST_CATALOG_CREDENTIAL)" || { echo 'Thiếu INGEST_CATALOG_CREDENTIAL — xem chú thích trong Makefile'; exit 1; }
	@$(S60_ENV) $(S60_PY)/silver_recover.py --apply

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
