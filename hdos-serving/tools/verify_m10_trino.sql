-- ═══════════════════════════════════════════════════════════════════════════════
-- ĐỐI CHIẾU TAY M10 — Chất lượng & An toàn người bệnh          (29/07/2026)
-- ═══════════════════════════════════════════════════════════════════════════════
--
-- Mỗi con số trên màn hình M10 phải dò ngược được tới dòng dữ liệu sinh ra nó.
-- Chạy file này rồi so từng mục với API — LỆCH LÀ CÓ LỖI, §12 chỉ ra lỗi ở đâu.
--
-- CHẠY TRÊN .60:
--     docker cp tools/verify_m10_trino.sql trino:/tmp/
--     docker exec -i trino trino --server localhost:8080 \
--         --catalog hdos_silver --schema hdos_silver \
--         --timezone Asia/Ho_Chi_Minh -f /tmp/verify_m10_trino.sql
--
-- API: http://192.168.100.60:8000/api/v1/m10/{kpis,byt-criteria,hai,incidents,filters}
--
-- ═══════════════════════════════════════════════════════════════════════════════
-- ⚠️⚠️ ĐỌC TRƯỚC TIÊN — BA WIDGET NEO THEO BA KỲ KHÁC NHAU
-- ═══════════════════════════════════════════════════════════════════════════════
--
--     83 tiêu chí   → QUÝ mới nhất CÓ DỮ LIỆU   (phòng QLCL nộp)
--     KSNK          → THÁNG mới nhất CÓ DỮ LIỆU (phòng KSNK nộp)
--     Sự cố y khoa  → THÁNG của mốc ghi nhận mới nhất (không gắn kỳ)
--
-- Ba phòng nộp theo ba nhịp, KHÔNG có gì bảo đảm chúng cùng kỳ. Vì thế mỗi card
-- mang nhãn kỳ riêng, và khi đối chiếu phải so ĐÚNG kỳ của widget đó.
--
-- Và: `ma_ky` là CHUỖI, seed_reset KHÔNG tịnh tiến nó. Sau vài lần reset, dữ liệu
-- ca mổ/khám đã trôi sang tháng khác trong khi kỳ vẫn ghi 2026-Q3. Đừng dùng
-- `current_date` để tìm "kỳ hiện tại" — dùng đúng CTE `ky` bên dưới.
--
-- ═══════════════════════════════════════════════════════════════════════════════
-- ⚠️ BỐN CÁI BẪY — kiểm chính chúng ở §10–§12
-- ═══════════════════════════════════════════════════════════════════════════════
--
--  1. TỶ LỆ LÀ SỐ PHI CỘNG. Luôn sum(tử)/sum(mẫu), KHÔNG BAO GIỜ avg(ty_le).
--  2. KHÔNG GỘP CHỈ TIÊU KHÁC HỆ SỐ. SSI có mẫu số là SỐ CA PHẪU THUẬT (hệ số
--     100); cộng vào số ngày-thiết bị rồi nhân 1000 là ra số không có đơn vị.
--  3. `chieu_tot` QUYẾT ĐỊNH DẤU PHÉP SO. VST là CAO_TOT — đạt là ≥ ngưỡng.
--  4. LỌC `co_du_lieu` KHI TÍNH ĐIỂM TRUNG BÌNH. Không lọc thì chia cho 83 trong
--     khi chỉ 80 tiêu chí có số liệu.
--
-- ═══════════════════════════════════════════════════════════════════════════════
-- ⚠️ BẪY THỨ NĂM, CỦA CHÍNH TRINO: `1.0` LÀ DECIMAL, KHÔNG PHẢI DOUBLE
-- ═══════════════════════════════════════════════════════════════════════════════
--
-- Viết `so_ca * 1.0 * he_so / so_ngay` thì cả phép tính chạy bằng số học DECIMAL,
-- và Trino cắt phần lẻ theo quy tắc scale của phép chia decimal:
--
--     2 * 1.0 * 1000 / 1217   →   1.6        (SAI)
--     CAST(2 AS double) * 1000 / 1217   →   1.643…   (ĐÚNG)
--
-- Sai số tới 0,04 trên một tỷ lệ nhiễm khuẩn là đủ để lật kết luận "đạt / không
-- đạt ngưỡng". Vì thế mọi phép chia trong file này ép `CAST(... AS double)`.
-- Đã vấp thật khi dựng file này: §12a báo 51/54 dòng "ty_le lệch" trong khi dữ
-- liệu hoàn toàn đúng — chính câu kiểm mới là cái sai.
--
-- (Backend KHÔNG dính bẫy này: repository chỉ `sum()` tử và mẫu rồi chia ở
-- Python — xem `quality_kpis/service.py::_ty_le`.)
--
-- ═══════════════════════════════════════════════════════════════════════════════


-- ── §1. Kỳ hiện hành của từng nghiệp vụ ───────────────────────────────────────
-- So với: nhãn kỳ trong `trend` của từng card /kpis.
SELECT 'BỘ 83 TIÊU CHÍ' AS nghiep_vu, k.ma_ky, k.ten_ky
FROM dim_ky_danh_gia k
WHERE k.loai_ky = 'QUY'
  AND k.ma_ky IN (SELECT DISTINCT ma_ky FROM fact_danh_gia_tieu_chi_chat_luong)
ORDER BY k.nam DESC, k.so_ky DESC LIMIT 1;

SELECT 'GIÁM SÁT KSNK' AS nghiep_vu, k.ma_ky, k.ten_ky
FROM dim_ky_danh_gia k
WHERE k.loai_ky = 'THANG'
  AND k.ma_ky IN (SELECT DISTINCT ma_ky FROM fact_giam_sat_nhiem_khuan)
ORDER BY k.nam DESC, k.so_ky DESC LIMIT 1;

SELECT 'SỔ SỰ CỐ' AS nghiep_vu,
       format_datetime(max(time_ghi_nhan_su_co), 'yyyy-MM') AS thang_neo
FROM fact_su_co_y_khoa;


-- ── §2. CARD 1 — điểm TB 83 tiêu chí, hai kỳ gần nhất ─────────────────────────
-- So với: card "83 tiêu chí BYT" (value + chênh lệch trong `trend`).
-- `so_tieu_chi` là MẪU SỐ THẬT — card ghi "80/83 tiêu chí có số liệu", không phải 83.
WITH ky AS (
  SELECT k.ma_ky, k.ten_ky,
         row_number() OVER (ORDER BY k.nam DESC, k.so_ky DESC) AS rn
  FROM dim_ky_danh_gia k
  WHERE k.loai_ky = 'QUY'
    AND k.ma_ky IN (SELECT DISTINCT ma_ky FROM fact_danh_gia_tieu_chi_chat_luong)
)
SELECT ky.rn, ky.ma_ky, ky.ten_ky,
       round(avg(f.diem_danh_gia), 2) AS diem_tb,
       count(f.ma_tieu_chi)           AS so_tieu_chi_co_so_lieu,
       max(t.diem_toi_da)             AS diem_toi_da
FROM ky
JOIN fact_danh_gia_tieu_chi_chat_luong f ON f.ma_ky = ky.ma_ky
JOIN dim_tieu_chi_chat_luong t ON t.ma_tieu_chi = f.ma_tieu_chi
WHERE ky.rn <= 2
  AND f.ma_phong_ban = 'TOAN_VIEN'
  AND coalesce(f.ban_ghi_hieu_luc, true)
  AND coalesce(f.co_du_lieu, true)
  AND f.diem_danh_gia IS NOT NULL
GROUP BY ky.rn, ky.ma_ky, ky.ten_ky
ORDER BY ky.rn;


-- ── §3. BẪY #4 — điểm TB SAI khi quên lọc `co_du_lieu` ────────────────────────
-- Hai con số dưới đây PHẢI KHÁC NHAU khi kỳ đang chấm dở. Bằng nhau nghĩa là
-- không có tiêu chí nào chưa chấm — lúc đó bộ seed mất một nhánh test.
WITH ky AS (
  SELECT k.ma_ky, row_number() OVER (ORDER BY k.nam DESC, k.so_ky DESC) AS rn
  FROM dim_ky_danh_gia k
  WHERE k.loai_ky = 'QUY'
    AND k.ma_ky IN (SELECT DISTINCT ma_ky FROM fact_danh_gia_tieu_chi_chat_luong)
)
SELECT count(*)                                              AS tong_dong,
       count_if(coalesce(co_du_lieu, true))                  AS co_so_lieu,
       count_if(NOT coalesce(co_du_lieu, true))              AS chua_cham,
       round(avg(diem_danh_gia), 3)                          AS dung_chia_theo_co_so_lieu,
       round(sum(diem_danh_gia) / count(*), 3)               AS sai_chia_cho_83
FROM fact_danh_gia_tieu_chi_chat_luong f
JOIN ky ON ky.ma_ky = f.ma_ky AND ky.rn = 1
WHERE f.ma_phong_ban = 'TOAN_VIEN' AND coalesce(f.ban_ghi_hieu_luc, true);


-- ── §4. Top 10 cần cải thiện ──────────────────────────────────────────────────
-- So với: GET /byt-criteria — cùng thứ tự, cùng điểm.
-- ⚠️ Sắp phụ theo `id_tieu_chi`, KHÔNG theo `ma_tieu_chi` (chuỗi "C10.1" đứng
--    ngay sau "C1.1" — sai thứ tự của chính văn bản QĐ6858).
WITH ky AS (
  SELECT k.ma_ky, row_number() OVER (ORDER BY k.nam DESC, k.so_ky DESC) AS rn
  FROM dim_ky_danh_gia k
  WHERE k.loai_ky = 'QUY'
    AND k.ma_ky IN (SELECT DISTINCT ma_ky FROM fact_danh_gia_tieu_chi_chat_luong)
)
SELECT f.ma_tieu_chi, t.ma_phan, f.diem_danh_gia, t.diem_toi_da, t.ten_tieu_chi
FROM fact_danh_gia_tieu_chi_chat_luong f
JOIN dim_tieu_chi_chat_luong t ON t.ma_tieu_chi = f.ma_tieu_chi
JOIN ky ON ky.ma_ky = f.ma_ky AND ky.rn = 1
WHERE f.ma_phong_ban = 'TOAN_VIEN'
  AND coalesce(f.ban_ghi_hieu_luc, true) AND coalesce(f.co_du_lieu, true)
  AND f.diem_danh_gia IS NOT NULL
ORDER BY f.diem_danh_gia ASC, t.id_tieu_chi
LIMIT 10;


-- ── §5. Bộ tiêu chí có đúng 83 và đúng cơ cấu phần không ──────────────────────
-- Phải ra: A 19 · B 14 · C 35 · D 11 · E 4, tổng 83. Lệch = danh mục sai.
SELECT p.ma_phan, p.so_tieu_chi AS khai_trong_dim, count(t.ma_tieu_chi) AS dem_thuc_te
FROM dim_phan_tieu_chi_cl p
LEFT JOIN dim_tieu_chi_chat_luong t ON t.ma_phan = p.ma_phan
GROUP BY p.ma_phan, p.so_tieu_chi
ORDER BY p.ma_phan;


-- ── §6. CARD 2 — sự cố y khoa trong tháng, tách 4 mức NC ──────────────────────
-- So với: card "Sự cố y khoa trong tháng" (value = tổng, `breakdown` = 4 dòng).
-- ⚠️ ĐI TỪ DIM, LEFT JOIN sang fact: tháng không có ca NC3 nào thì mức đó vẫn
--    phải hiện với số 0. Đi từ fact là card NC3 biến mất khỏi màn hình.
SELECT l.ma_loai_su_co, count(f.id_su_co) AS so_luong
FROM dim_loai_su_co l
LEFT JOIN fact_su_co_y_khoa f
       ON f.ma_loai_su_co = l.ma_loai_su_co
      AND date_trunc('month', f.time_ghi_nhan_su_co)
          = (SELECT date_trunc('month', max(time_ghi_nhan_su_co)) FROM fact_su_co_y_khoa)
GROUP BY l.ma_loai_su_co
ORDER BY l.ma_loai_su_co;


-- ── §7. CARD 3 — HAI Rate tổng hợp, hai tháng gần nhất ────────────────────────
-- So với: card "HAI Rate" (value + "N ca / M ngày-nguy cơ" trong `trend`).
-- ⚠️ BẪY #1 + #2: sum(tử)/sum(mẫu), và CHỈ gộp chỉ tiêu cùng hệ số 1000.
WITH ky AS (
  SELECT k.ma_ky, k.ten_ky,
         row_number() OVER (ORDER BY k.nam DESC, k.so_ky DESC) AS rn
  FROM dim_ky_danh_gia k
  WHERE k.loai_ky = 'THANG'
    AND k.ma_ky IN (SELECT DISTINCT ma_ky FROM fact_giam_sat_nhiem_khuan)
)
SELECT ky.rn, ky.ma_ky, ky.ten_ky,
       sum(g.so_ca_nhiem_khuan) AS tu_so,
       sum(g.so_ngay_nguy_co)   AS mau_so,
       round(CAST(sum(g.so_ca_nhiem_khuan) AS double) * 1000
             / sum(g.so_ngay_nguy_co), 2) AS hai_rate
FROM ky
JOIN fact_giam_sat_nhiem_khuan g ON g.ma_ky = ky.ma_ky
JOIN dim_chi_tieu_ksnk c ON c.ma_chi_tieu_ksnk = g.ma_chi_tieu_ksnk
WHERE ky.rn <= 2
  AND c.nhom_chi_tieu IN ('THIET_BI', 'PHAU_THUAT')
  AND c.he_so_quy_doi = 1000
GROUP BY ky.rn, ky.ma_ky, ky.ten_ky
ORDER BY ky.rn;


-- ── §8. Biểu đồ KSNK — mỗi chỉ tiêu một dòng, kỳ hiện hành ────────────────────
-- So với: GET /hai.
-- ⚠️ ĐI TỪ DIM: chỉ tiêu chưa nộp số trong kỳ vẫn phải hiện, với ty_le NULL
--    (không phải 0 — 0 nghĩa là "không có ca nhiễm khuẩn nào").
WITH ky AS (
  SELECT k.ma_ky, row_number() OVER (ORDER BY k.nam DESC, k.so_ky DESC) AS rn
  FROM dim_ky_danh_gia k
  WHERE k.loai_ky = 'THANG'
    AND k.ma_ky IN (SELECT DISTINCT ma_ky FROM fact_giam_sat_nhiem_khuan)
)
SELECT c.ma_chi_tieu_ksnk, c.nhom_chi_tieu, c.chieu_tot, c.he_so_quy_doi,
       coalesce(sum(g.so_ca_nhiem_khuan), 0) AS tu_so,
       coalesce(sum(g.so_ngay_nguy_co), 0)   AS mau_so,
       CASE WHEN sum(g.so_ngay_nguy_co) > 0
            THEN round(CAST(sum(g.so_ca_nhiem_khuan) AS double) * c.he_so_quy_doi
                       / sum(g.so_ngay_nguy_co), 3) END AS ty_le,
       coalesce(max(g.nguong_ap_dung), c.nguong_noi_bo, c.nguong_khuyen_cao_who) AS nguong,
       round(avg(g.diem_danh_gia), 2) AS diem_tb,
       count(g.ma_phong_ban) AS so_khoa
FROM dim_chi_tieu_ksnk c
LEFT JOIN fact_giam_sat_nhiem_khuan g
       ON g.ma_chi_tieu_ksnk = c.ma_chi_tieu_ksnk
      AND g.ma_ky = (SELECT ma_ky FROM ky WHERE rn = 1)
GROUP BY c.id_chi_tieu_ksnk, c.ma_chi_tieu_ksnk, c.nhom_chi_tieu, c.chieu_tot,
         c.he_so_quy_doi, c.nguong_noi_bo, c.nguong_khuyen_cao_who
ORDER BY c.id_chi_tieu_ksnk;


-- ── §9. Bảng sự cố y khoa trong tháng ─────────────────────────────────────────
-- So với: GET /incidents (trang 1). Sắp: mức NẶNG trước, rồi mới nhất trước.
-- ⚠️ JOIN LỆCH TÊN: f.ma_trang_thai_rca = r.ma_trang_thai (viết chữ thường,
--    KHÔNG bọc nháy kép — Trino trả tên cột đã hạ chữ thường).
SELECT f.id_su_co, f.phan_loai_su_co, f.ma_loai_su_co,
       coalesce(d.ten_phong_ban, f.ma_phong_ban) AS khoa,
       r.mo_ta_trang_thai_rca,
       coalesce(r.la_da_dong, false) AS da_dong,
       f.time_deadline_xu_ly,
       (NOT coalesce(r.la_da_dong, false)
        AND f.time_deadline_xu_ly < localtimestamp) AS qua_han
FROM fact_su_co_y_khoa f
LEFT JOIN dim_trang_thai_rca r ON r.ma_trang_thai = f.ma_trang_thai_rca
LEFT JOIN dim_phong_ban d ON d.ma_phong_ban = f.ma_phong_ban
WHERE date_trunc('month', f.time_ghi_nhan_su_co)
      = (SELECT date_trunc('month', max(time_ghi_nhan_su_co)) FROM fact_su_co_y_khoa)
ORDER BY f.ma_loai_su_co DESC, f.time_ghi_nhan_su_co DESC, f.id_su_co;


-- ── §10. BẪY #1 — chứng minh tỷ lệ là số PHI CỘNG ─────────────────────────────
-- `dung_gop_tu_mau` và `sai_avg_ty_le` phải KHÁC NHAU. Bằng nhau chỉ xảy ra khi
-- mọi khoa có cùng mẫu số — không phải trường hợp thật.
WITH ky AS (
  SELECT k.ma_ky, row_number() OVER (ORDER BY k.nam DESC, k.so_ky DESC) AS rn
  FROM dim_ky_danh_gia k
  WHERE k.loai_ky = 'THANG'
    AND k.ma_ky IN (SELECT DISTINCT ma_ky FROM fact_giam_sat_nhiem_khuan)
)
SELECT g.ma_chi_tieu_ksnk,
       round(CAST(sum(g.so_ca_nhiem_khuan) AS double) * 1000
             / sum(g.so_ngay_nguy_co), 3) AS dung_gop_tu_mau,
       round(avg(g.ty_le), 3) AS sai_avg_ty_le,
       count(*) AS so_khoa
FROM fact_giam_sat_nhiem_khuan g
JOIN dim_chi_tieu_ksnk c ON c.ma_chi_tieu_ksnk = g.ma_chi_tieu_ksnk
JOIN ky ON ky.ma_ky = g.ma_ky AND ky.rn = 1
WHERE c.he_so_quy_doi = 1000
GROUP BY g.ma_chi_tieu_ksnk
HAVING count(*) > 1
ORDER BY 1;


-- ── §11. BẪY #3 — `dat_nguong` có so ĐÚNG CHIỀU không ─────────────────────────
-- PHẢI TRẢ 0 DÒNG. Ra dòng nào nghĩa là bên gửi so ngược chiều với `chieu_tot`
-- (vệ sinh tay 88% bị đánh "không đạt" vì vượt ngưỡng 85).
SELECT g.ma_ky, g.ma_chi_tieu_ksnk, g.ma_phong_ban, c.chieu_tot,
       g.ty_le,
       coalesce(g.nguong_ap_dung, c.nguong_noi_bo, c.nguong_khuyen_cao_who) AS nguong,
       g.dat_nguong AS ben_gui_ket_luan
FROM fact_giam_sat_nhiem_khuan g
JOIN dim_chi_tieu_ksnk c ON c.ma_chi_tieu_ksnk = g.ma_chi_tieu_ksnk
WHERE g.dat_nguong IS DISTINCT FROM (
        CASE WHEN c.chieu_tot = 'CAO_TOT'
             THEN g.ty_le >= coalesce(g.nguong_ap_dung, c.nguong_noi_bo, c.nguong_khuyen_cao_who)
             ELSE g.ty_le <= coalesce(g.nguong_ap_dung, c.nguong_noi_bo, c.nguong_khuyen_cao_who)
        END);


-- ── §12. Bốn bất biến — MỌI TRUY VẤN DƯỚI ĐÂY PHẢI TRẢ 0 DÒNG ─────────────────

-- 12a. `ty_le` bên gửi không khớp tử/mẫu × hệ số ⇒ hai bên hiểu khác về mẫu số.
SELECT 'ty_le lệch tử/mẫu' AS loi, g.ma_ky, g.ma_chi_tieu_ksnk, g.ma_phong_ban,
       g.ty_le AS ben_gui,
       round(CAST(g.so_ca_nhiem_khuan AS double) * c.he_so_quy_doi
             / g.so_ngay_nguy_co, 3) AS ta_tinh
FROM fact_giam_sat_nhiem_khuan g
JOIN dim_chi_tieu_ksnk c ON c.ma_chi_tieu_ksnk = g.ma_chi_tieu_ksnk
WHERE g.so_ngay_nguy_co > 0
  AND abs(CAST(g.ty_le AS double) - CAST(g.so_ca_nhiem_khuan AS double)
          * c.he_so_quy_doi / g.so_ngay_nguy_co) > 0.001;

-- 12b. `phan_loai_su_co` lệch quy ước NC0 = Near-miss (cột dẫn xuất trôi khỏi gốc).
SELECT 'phan_loai lệch NC' AS loi, id_su_co, ma_loai_su_co, phan_loai_su_co
FROM fact_su_co_y_khoa
WHERE (phan_loai_su_co = 'Near-miss') <> (ma_loai_su_co = 'NC0');

-- 12c. Khoá ngoại treo — kể cả cặp LỆCH TÊN ma_trang_thai_RCA ↛ ma_trang_thai.
SELECT 'FK RCA treo' AS loi, f.id_su_co, f.ma_trang_thai_rca
FROM fact_su_co_y_khoa f
LEFT JOIN dim_trang_thai_rca r ON r.ma_trang_thai = f.ma_trang_thai_rca
WHERE f.ma_trang_thai_rca IS NOT NULL AND r.ma_trang_thai IS NULL;

-- 12d. Điểm nằm ngoài thang của CHÍNH tiêu chí đó (không phải [1,5] cứng).
SELECT 'điểm ngoài thang' AS loi, f.ma_ky, f.ma_tieu_chi, f.diem_danh_gia, t.diem_toi_da
FROM fact_danh_gia_tieu_chi_chat_luong f
JOIN dim_tieu_chi_chat_luong t ON t.ma_tieu_chi = f.ma_tieu_chi
WHERE f.diem_danh_gia IS NOT NULL
  AND (f.diem_danh_gia < 1 OR f.diem_danh_gia > t.diem_toi_da);

-- 12e. Khoá ghép bị trùng ⇒ upsert đã nuốt mất dòng (hoặc sắp nuốt).
SELECT 'khoá ghép 83 trùng' AS loi, ma_ky, ma_tieu_chi, ma_phong_ban, count(*) AS n
FROM fact_danh_gia_tieu_chi_chat_luong
GROUP BY ma_ky, ma_tieu_chi, ma_phong_ban HAVING count(*) > 1;

SELECT 'khoá ghép KSNK trùng' AS loi, ma_ky, ma_chi_tieu_ksnk, ma_phong_ban, count(*) AS n
FROM fact_giam_sat_nhiem_khuan
GROUP BY ma_ky, ma_chi_tieu_ksnk, ma_phong_ban HAVING count(*) > 1;
