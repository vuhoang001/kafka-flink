-- Setup nguồn CDC cho tb_serviceinvoice trên HIS (ehchis_0604 @ 192.168.100.67).
-- Chạy bằng SUPERUSER:
--   psql -h 192.168.100.67 -p 5432 -U <superuser> -d ehchis_0604 -f cdc/hdos-serviceinvoice-setup.sql
--
-- Điều kiện đã có sẵn (làm từ đợt tb_patient, xem cdc/hdos-cdc-setup.sql):
--   ✓ wal_level = logical            (đã restart cluster 2026-07-13)
--   ✓ max_slot_wal_keep_size = 10GB  (van an toàn — thà mất slot còn hơn đầy disk)
--   ✓ role cdc_user (REPLICATION)
-- Script này CHỈ thêm phần cho tb_serviceinvoice.

-- ── 1. Quyền đọc đúng 1 bảng ────────────────────────────────────────────────
GRANT SELECT ON public.tb_serviceinvoice TO cdc_user;

-- ── 2. Publication RIÊNG — CỐ Ý không dùng lại hdos_pub ──────────────────────
-- hdos_pub đang phục vụ slot `hdos_patient_slot` ĐANG CHẠY. Thêm bảng vào đó sẽ
-- bắt slot của patient decode luôn thay đổi của serviceinvoice (427k dòng) → tăng
-- tải WAL cho một pipeline đang chạy tốt. Publication riêng = cách ly hoàn toàn.
DO $$ BEGIN
    CREATE PUBLICATION hdos_invoice_pub FOR TABLE public.tb_serviceinvoice;
EXCEPTION WHEN duplicate_object THEN
    RAISE NOTICE 'hdos_invoice_pub đã tồn tại, bỏ qua';
END $$;

-- ── 3. REPLICA IDENTITY FULL: BẮT BUỘC ──────────────────────────────────────
-- Đã trả giá để học điều này với tb_patient (2026-07-13): để DEFAULT thì snapshot
-- chạy ngon nhưng UPDATE ĐẦU TIÊN giết job Flink:
--   IllegalStateException: The "before" field of UPDATE message is null
-- Flink debezium-avro-confluent cần before-image. Không lách được.
--
-- CÁI GIÁ Ở ĐÂY RẺ: tb_serviceinvoice chỉ 32 cột (bản thiết kế ghi 64 — sai, đếm
-- gấp đôi). So với tb_patientrecord 441 cột thì FULL ở đây gần như không đáng kể.
ALTER TABLE public.tb_serviceinvoice REPLICA IDENTITY FULL;

-- ── Kiểm chứng ──────────────────────────────────────────────────────────────
SHOW wal_level;                                                    -- logical
SELECT relreplident FROM pg_class WHERE relname = 'tb_serviceinvoice';  -- 'f'
SELECT * FROM pg_publication_tables WHERE pubname = 'hdos_invoice_pub';
SELECT has_table_privilege('cdc_user','public.tb_serviceinvoice','SELECT');

-- Sau khi connector chạy, canh slot (tăng đều không tụt = kẹt):
--   SELECT slot_name, active,
--          pg_size_pretty(pg_wal_lsn_diff(pg_current_wal_lsn(), restart_lsn)) AS wal_lag
--   FROM pg_replication_slots;

-- ── GỠ KHẨN CẤP ─────────────────────────────────────────────────────────────
--   SELECT pg_drop_replication_slot('hdos_invoice_slot');
--   DROP PUBLICATION IF EXISTS hdos_invoice_pub;
--   ALTER TABLE public.tb_serviceinvoice REPLICA IDENTITY DEFAULT;
