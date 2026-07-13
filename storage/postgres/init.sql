-- Database riêng cho Iceberg REST catalog — lưu metadata bảng (con trỏ
-- "bảng X → metadata.json mới nhất"). Có nó, restart iceberg-rest không mất bảng.
--
-- ⚠️ ĐỪNG XOÁ Postgres service vì tưởng nó là đồ demo: iceberg-rest trỏ
-- CATALOG_URI vào jdbc:postgresql://postgres:5432/catalogdb. Mất database này là
-- mất toàn bộ metadata bảng Iceberg của HDOS.
CREATE DATABASE catalogdb;
