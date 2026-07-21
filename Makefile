# ─────────────────────────────────────────────────────────────
# Makefile — phím tắt chạy Spark job trong container
#
# ⚠️ Dòng lệnh dưới mỗi target phải thụt bằng TAB thật (không phải dấu cách).
#
# Cách dùng:  make up  /  make explore  /  make bronze
# ─────────────────────────────────────────────────────────────

.PHONY: up down maintenance trino cdc-up cdc-status flink-up \
        airflow-up airflow-pass hdos-up \
        hdos-bronze hdos-silver hdos-gold hdos-all \
        hdos-cdc-deploy hdos-cdc-wait hdos-cdc-flink hdos-cdc-count \
        hdos-cdc-status hdos-cdc-down \
        hdos-inv-deploy hdos-inv-wait hdos-inv-flink hdos-inv-count \
        hdos-inv-status hdos-inv-down

# ── Hạ tầng ──
# ⚠️ postgres KHÔNG phải đồ demo: iceberg-rest lưu metadata catalog vào
#    jdbc:postgresql://postgres:5432/catalogdb. Tắt/xoá nó là mất bảng Iceberg.
up:
	docker compose up -d minio minio-init postgres iceberg-rest spark-master spark-worker

down:
	docker compose down

# ── Kafka stack (nền cho CDC HDOS) ──
cdc-up:
	docker compose up -d postgres broker schema-registry kafka-connect

cdc-status:
	@docker ps --format '{{.Names}}\t{{.Status}}' | grep -E 'postgres|broker|schema|connect' || true
	@echo '--- connectors ---'
	@curl -s http://localhost:8083/connectors || echo '(kafka-connect chưa sẵn sàng)'

flink-up:
	docker compose up -d flink-jobmanager flink-taskmanager minio iceberg-rest

# ── CDC HDOS: HIS tb_patient → Kafka → Iceberg hdos_bronze.patient_cdc ──
# Điều kiện: DBA đã bật wal_level=logical + chạy cdc/hdos-cdc-setup.sql trên HIS,
# và tb_patient phải là REPLICA IDENTITY FULL (Flink debezium-avro cần before-image).
#
# ⚠️ Kafka Connect 7.4 (Kafka 3.4) CHƯA có API reset offset. Offset lưu theo TÊN
# connector và KHÔNG bị xoá khi DELETE connector → deploy lại cùng tên sẽ bị
# Debezium coi là "snapshot xong rồi", bỏ qua snapshot, không tạo topic, Flink chết
# vì UnknownTopicOrPartition. Muốn snapshot lại: đổi CDC_CONN sang tên mới.
CDC_CONN = hdos-patient-src

hdos-cdc-deploy:
	curl -X PUT http://localhost:8083/connectors/$(CDC_CONN)/config \
		-H "Content-Type: application/json" \
		-d @cdc/hdos-patient-connector.json

# Đợi Debezium snapshot xong (topic xuất hiện) RỒI mới submit Flink — submit sớm
# thì Flink không thấy topic và fail ngay.
hdos-cdc-wait:
	@echo 'Doi topic hdos.public.tb_patient xuat hien...'
	@until docker exec broker kafka-topics --bootstrap-server localhost:9092 \
		--list 2>/dev/null | grep -qx 'hdos.public.tb_patient'; do sleep 3; done
	@echo 'Topic da co. Offset hien tai:'
	@docker exec broker kafka-run-class kafka.tools.GetOffsetShell \
		--bootstrap-server localhost:9092 --topic hdos.public.tb_patient

hdos-cdc-flink:
	docker exec flink-jobmanager flink run -d \
		-pyfs /opt/flink/jobs/cdc_common.py \
		-py /opt/flink/jobs/hdos_patient_cdc.py

hdos-cdc-count:
	@docker exec trino trino --execute "SELECT count(*) FROM iceberg.hdos_bronze.patient_cdc"

# Trạng thái connector + slot (canh wal_lag: tăng đều không tụt = slot kẹt)
hdos-cdc-status:
	@curl -s http://localhost:8083/connectors/$(CDC_CONN)/status | python3 -m json.tool

# Tắt CDC ĐÚNG CÁCH: xoá connector RỒI drop slot. Bỏ qua bước drop slot thì WAL
# phình trên HIS cho tới khi chạm max_slot_wal_keep_size (10GB).
hdos-cdc-down:
	-curl -s -X DELETE http://localhost:8083/connectors/$(CDC_CONN)
	@echo 'Da xoa connector. Gio DROP SLOT tren HIS:'
	@echo "  SELECT pg_drop_replication_slot('hdos_patient_slot');"

# ── CDC HDOS #2: HIS tb_serviceinvoice → iceberg.hdos_bronze.serviceinvoice_cdc ──
# Slot + publication RIÊNG (hdos_invoice_slot / hdos_invoice_pub) → cách ly hoàn
# toàn với CDC patient đang chạy. Điều kiện: chạy cdc/hdos-serviceinvoice-setup.sql.
# Đổi tên INV_CONN khi cần snapshot lại (Connect 7.4 không reset offset được).
INV_CONN = hdos-invoice-src

hdos-inv-deploy:
	curl -X PUT http://localhost:8083/connectors/$(INV_CONN)/config \
		-H "Content-Type: application/json" \
		-d @cdc/hdos-serviceinvoice-connector.json

hdos-inv-wait:
	@echo 'Doi topic hdos.public.tb_serviceinvoice xuat hien...'
	@until docker exec broker kafka-topics --bootstrap-server localhost:9092 \
		--list 2>/dev/null | grep -qx 'hdos.public.tb_serviceinvoice'; do sleep 3; done
	@docker exec broker kafka-run-class kafka.tools.GetOffsetShell \
		--bootstrap-server localhost:9092 --topic hdos.public.tb_serviceinvoice

hdos-inv-flink:
	docker exec flink-jobmanager flink run -d \
		-pyfs /opt/flink/jobs/cdc_common.py \
		-py /opt/flink/jobs/hdos_serviceinvoice_cdc.py

hdos-inv-count:
	@docker exec trino trino --execute "SELECT count(*) FROM iceberg.hdos_bronze.serviceinvoice_cdc"

hdos-inv-status:
	@curl -s http://localhost:8083/connectors/$(INV_CONN)/status | python3 -m json.tool

hdos-inv-down:
	-curl -s -X DELETE http://localhost:8083/connectors/$(INV_CONN)
	@echo 'Da xoa connector. Gio DROP SLOT tren HIS:'
	@echo "  SELECT pg_drop_replication_slot('hdos_invoice_slot');"

# ── Airflow (Phase 6): orchestrator ──
airflow-up:
	docker compose up -d airflow
	@echo 'Airflow UI: http://localhost:8081  (user: admin)'

# Lấy password admin (airflow standalone tự sinh)
airflow-pass:
	@docker exec airflow cat /opt/airflow/standalone_admin_password.txt 2>/dev/null && echo \
		|| docker logs airflow 2>&1 | grep -i 'password' | tail -3

# ── HDOS Serving API (mock data demo 21 module) ──
hdos-up:
	docker compose up -d --build hdos-serving
	@echo 'HDOS API: http://localhost:8000/docs'

# ── Job HDOS (nguồn HIS Postgres qua JDBC) ──
HDOS_SUBMIT = docker exec spark-master /opt/spark/bin/spark-submit \
	--master spark://spark-master:7077 \
	--py-files /opt/spark/jobs/spark_session.py,/opt/spark/jobs/hdos/hdos_common.py

# Iceberg maintenance: dọn snapshot + small-file toàn catalog
maintenance:
	$(HDOS_SUBMIT) /opt/spark/jobs/iceberg_maintenance.py

hdos-bronze:
	$(HDOS_SUBMIT) /opt/spark/jobs/hdos/hdos_bronze.py

hdos-silver:
	$(HDOS_SUBMIT) /opt/spark/jobs/hdos/hdos_silver.py

hdos-gold:
	$(HDOS_SUBMIT) /opt/spark/jobs/hdos/hdos_gold.py

hdos-all: hdos-bronze hdos-silver hdos-gold

# Mở Trino CLI tương tác (bảng đẹp, có header). Thoát: quit
# -e LANG/LC_ALL=C.UTF-8: locale trong container mặc định là ASCII → Trino CLI
# escape mọi byte ≥0x80 thành <XX> (vd chữ "Đ" ra <C4><90>). Ép UTF-8 để render
# tiếng Việt đúng. (Dữ liệu vẫn luôn đúng UTF-8, đây chỉ là hiển thị của CLI.)
trino:
	docker exec -it -e LANG=C.UTF-8 -e LC_ALL=C.UTF-8 trino trino
