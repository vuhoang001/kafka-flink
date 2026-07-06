-- Setup nguồn CDC cho Olist sellers (Phase 4) — idempotent, chạy lại vô hại.
-- Đây là script hóa các lệnh đã làm tay (docs/olist/cdc-source-setup.md) để
-- dựng lại được trên môi trường mới (bài học: server thiếu sạch vì setup tay).
--
-- Chạy:  psql -h <host> -p <port> -U postgres -d mydb -f cdc/olist-cdc-setup.sql
-- Seed data (chạy sau script này, từ thư mục repo):
--   psql ... -c "\copy olist.sellers(seller_id, zip_code_prefix, city, state) FROM 'data/olist/olist_sellers_dataset.csv' CSV HEADER"

-- Tầng 2 — role least-privilege cho Debezium
DO $$ BEGIN
    CREATE ROLE cdc_user WITH LOGIN PASSWORD 'cdc_pass' REPLICATION;
EXCEPTION WHEN duplicate_object THEN
    RAISE NOTICE 'cdc_user đã tồn tại, bỏ qua';
END $$;

-- Namespace riêng cho source
CREATE SCHEMA IF NOT EXISTS olist;
GRANT USAGE ON SCHEMA olist TO cdc_user;

-- Tầng 3a — bảng nguồn có PRIMARY KEY
CREATE TABLE IF NOT EXISTS olist.sellers (
    seller_id       text PRIMARY KEY,
    zip_code_prefix text,           -- giữ text: zip có số 0 đầu
    city            text,
    state           text,
    updated_at      timestamptz NOT NULL DEFAULT now()
);

-- Tầng 3b — before-image đầy đủ cho UPDATE (Flink debezium-avro cần)
ALTER TABLE olist.sellers REPLICA IDENTITY FULL;

-- Tầng 2 — quyền snapshot + đọc (kể cả bảng tạo sau này)
GRANT SELECT ON ALL TABLES IN SCHEMA olist TO cdc_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA olist GRANT SELECT ON TABLES TO cdc_user;

-- Tầng 3c — publication tường minh, chỉ sellers được stream
DO $$ BEGIN
    CREATE PUBLICATION olist_pub FOR TABLE olist.sellers;
EXCEPTION WHEN duplicate_object THEN
    RAISE NOTICE 'olist_pub đã tồn tại, bỏ qua';
END $$;

-- Kiểm chứng nhanh
SHOW wal_level;
SELECT relreplident FROM pg_class WHERE relname = 'sellers';  -- 'f' = FULL
SELECT * FROM pg_publication_tables WHERE pubname = 'olist_pub';
