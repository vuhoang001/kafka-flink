-- Setup nguồn CDC cho HDOS tb_patient trên HIS (ehchis_0604 @ 192.168.100.67).
-- Chạy bằng SUPERUSER (tạo role/publication cần quyền cao):
--   psql -h 192.168.100.67 -p 5432 -U <superuser> -d ehchis_0604 -f cdc/hdos-cdc-setup.sql
--
-- ┌─ ĐỌC TRƯỚC KHI CHẠY ─────────────────────────────────────────────────────┐
-- │ Đây là DB BỆNH VIỆN ĐANG CHẠY THẬT. Script này KHÔNG sửa dữ liệu và      │
-- │ KHÔNG sửa cấu trúc bảng, nhưng nó tạo replication slot — thứ có thể      │
-- │ làm SẬP DB nếu bỏ mặc (xem Bước 0 và mục GỠ KHẨN CẤP cuối file).         │
-- └─────────────────────────────────────────────────────────────────────────┘

-- ── Bước 0 — CẦN DBA + RESTART POSTGRES (không làm được bằng script này) ────
--
-- Hiện trạng đo được ngày 2026-07-13:
--   wal_level              = replica   → PHẢI đổi thành logical, nếu không
--                                        Debezium không chạy được.
--   max_slot_wal_keep_size = -1        → Postgres giữ WAL VÔ HẠN cho slot.
--                                        Nếu Kafka Connect chết / stack tắt mà
--                                        slot còn sống, WAL chất đống đến khi
--                                        ĐẦY DISK → HIS SẬP. Đây là cách kinh
--                                        điển giết một Postgres production.
--
-- Đề nghị DBA chạy (rồi restart Postgres — wal_level cần restart, không reload):
--   ALTER SYSTEM SET wal_level = 'logical';
--   ALTER SYSTEM SET max_slot_wal_keep_size = '10GB';  -- van an toàn: thà mất
--                                                      -- slot còn hơn mất DB
--   -- restart postgres
--   SHOW wal_level;                    -- phải ra 'logical'
--
-- max_replication_slots = 10, max_wal_senders = 10, hiện 0 slot → còn chỗ, OK.

-- ── Bước 1 — role least-privilege cho Debezium ──────────────────────────────
-- KHÔNG dùng lh_serving: role đó đang là SUPERUSER, cho Debezium cầm superuser
-- vào HIS là rủi ro không cần thiết. cdc_user chỉ được REPLICATION + SELECT.
DO $$ BEGIN
    CREATE ROLE cdc_user WITH LOGIN PASSWORD 'cdc_pass' REPLICATION;
EXCEPTION WHEN duplicate_object THEN
    RAISE NOTICE 'cdc_user đã tồn tại, bỏ qua';
END $$;

GRANT USAGE ON SCHEMA public TO cdc_user;

-- Chỉ đúng 1 bảng. KHÔNG cấp SELECT toàn schema (1460 bảng, đầy PII).
GRANT SELECT ON public.tb_patient TO cdc_user;

-- ── Bước 2 — publication tường minh ─────────────────────────────────────────
-- Chỉ tb_patient được stream. publication.autocreate.mode=disabled ở connector
-- nên Debezium sẽ KHÔNG tự tạo/sửa publication — nó chỉ được đọc cái này.
DO $$ BEGIN
    CREATE PUBLICATION hdos_pub FOR TABLE public.tb_patient;
EXCEPTION WHEN duplicate_object THEN
    RAISE NOTICE 'hdos_pub đã tồn tại, bỏ qua';
END $$;

-- ── Bước 3 — REPLICA IDENTITY FULL: BẮT BUỘC ────────────────────────────────
-- Đã thử để DEFAULT (chỉ ghi PK vào before-image) và nó VỠ THẬT (2026-07-13):
--   Flink debezium-avro-confluent ném:
--     IllegalStateException: The "before" field of UPDATE message is null
--   → snapshot chạy ngon (toàn INSERT), nhưng UPDATE ĐẦU TIÊN giết job Flink.
-- Flink cần before-image để dựng UPDATE_BEFORE cho changelog. Không có cách lách
-- ở tầng Debezium/Flink nếu vẫn dùng format debezium-avro-confluent.
--
-- CÁI GIÁ (chấp nhận): mỗi UPDATE lên tb_patient bắt Postgres ghi before-image
-- đủ 129 cột vào WAL. OK vì ehchis_0604 là bản copy cho DW, không phải instance
-- phục vụ lâm sàng. KHÔNG làm thế này trên HIS production thật.
ALTER TABLE public.tb_patient REPLICA IDENTITY FULL;

-- ── Kiểm chứng ──────────────────────────────────────────────────────────────
SHOW wal_level;                                   -- kỳ vọng: logical
SHOW max_slot_wal_keep_size;                      -- kỳ vọng: KHÔNG phải -1
SELECT rolname, rolreplication, rolsuper FROM pg_roles WHERE rolname = 'cdc_user';
SELECT * FROM pg_publication_tables WHERE pubname = 'hdos_pub';
SELECT relreplident FROM pg_class WHERE relname = 'tb_patient';   -- kỳ vọng 'f' = FULL

-- Sau khi connector chạy, theo dõi slot — cột lag là thứ phải canh:
--   SELECT slot_name, active,
--          pg_size_pretty(pg_wal_lsn_diff(pg_current_wal_lsn(), restart_lsn)) AS wal_lag
--   FROM pg_replication_slots;
-- wal_lag tăng đều mà không tụt = slot đang kẹt → xử lý NGAY.

-- ── GỠ KHẨN CẤP (nếu WAL phình / cần tắt CDC gấp) ───────────────────────────
-- Xoá slot là an toàn cho HIS (chỉ mất CDC, phải snapshot lại từ đầu):
--   SELECT pg_drop_replication_slot('hdos_patient_slot');
--   DROP PUBLICATION IF EXISTS hdos_pub;
