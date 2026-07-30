-- ═══════════════════════════════════════════════════════════════════════════════
-- ĐỐI CHIẾU TAY M06 — Tài chính: doanh thu · viện phí · hồ sơ BHYT   (30/07/2026)
-- ═══════════════════════════════════════════════════════════════════════════════
--
-- Mỗi con số trên màn hình M06 phải dò ngược được tới dòng dữ liệu sinh ra nó.
-- Chạy file này rồi so từng mục với API — LỆCH LÀ CÓ LỖI, §11 chỉ ra lỗi ở đâu.
--
-- CHẠY TRÊN .60:
--     docker cp tools/verify_m06_trino.sql trino:/tmp/
--     docker exec -i trino trino --server localhost:8080 \
--         --catalog hdos_silver --schema hdos_silver \
--         --timezone Asia/Ho_Chi_Minh -f /tmp/verify_m06_trino.sql
--
-- API: http://192.168.100.60:8000/api/v1/m06/{kpis,revenue/hourly,revenue/breakdown,
--      revenue/detail,billing-alerts,rcm/kpis,insurance-claims}
--
-- ═══════════════════════════════════════════════════════════════════════════════
-- ⚠️⚠️ ĐỌC TRƯỚC TIÊN — BA NHÓM CHỈ SỐ NEO THEO BA MỐC KHÁC NHAU
-- ═══════════════════════════════════════════════════════════════════════════════
--
--     doanh thu     → NGÀY BÁO CÁO   = max(date_key) của fact_thu_ngan
--     sai lệch RPA  → NGÀY ĐỐI SOÁT  = max(date(time_doi_soat)) CÓ LỖI
--     chu kỳ RCM    → THÁNG          = tháng của mốc GỬI (clean claim) hoặc mốc
--                                      NHẬN KẾT QUẢ (denial · days in A/R)
--
-- Thu ngân chạy realtime, RPA quét theo mẻ, BHXH trả lời theo tuần — ba mốc không
-- bao giờ trùng. Khi đối chiếu phải so ĐÚNG mốc của widget đó, đừng lấy
-- `current_date` cho tất cả.
--
-- ═══════════════════════════════════════════════════════════════════════════════
-- ⚠️ NĂM CÁI BẪY — kiểm chính chúng ở §9–§11
-- ═══════════════════════════════════════════════════════════════════════════════
--
--  1. `la_doanh_thu` LÀ BOOLEAN. Viết `WHERE f.la_doanh_thu`, KHÔNG `= 1` — Trino
--     không so boolean với số nguyên, cả câu hỏng chứ không phải lệch số.
--  2. `fact_chi_dinh_dich_vu` LÀ CHI PHÍ, KHÔNG PHẢI DOANH THU. Cộng nó vào
--     `fact_thu_ngan` là đếm hai lần cùng một đồng tiền.
--  3. NĂM CỘT TIỀN CÓ QUAN HỆ: thanh_tien = bhyt_tra + bn_tra; bn_tra = bncct + bntt.
--  4. KẾ HOẠCH CHỈ CÓ CẤP THÁNG (`thang_key` YYYYMM). Kế hoạch ngày = chia đều cho
--     số ngày trong tháng — là XẤP XỈ, không phải con số Phòng TCKT giao.
--  5. `so_tien_rui_ro` CHỈ CÓ NGHĨA KHI `kq_ra_soat <> 'OK'`. Cộng trần cả cột là
--     báo động cho hồ sơ đã sửa xong.
--
-- ═══════════════════════════════════════════════════════════════════════════════
-- ⚠️ BẪY THỨ SÁU, CỦA CHÍNH TRINO: CỘT VIẾT HOA TRẢ VỀ CHỮ THƯỜNG
-- ═══════════════════════════════════════════════════════════════════════════════
--
-- `loi_RPA`, `time_BHXH_tra_ket_qua`, `ma_benh_ICD10`, `ma_trang_thai_BHYT` giữ
-- chữ hoa theo spec trong Iceberg, nhưng Trino trả tên đã HẠ CHỮ THƯỜNG. SQL viết
--     f.loi_rpa          ✅        "loi_RPA"          ❌ (bọc nháy kép mới hỏng)
-- Viết `f.loi_RPA` không nháy kép vẫn chạy (Trino tự hạ), nhưng cả file này dùng
-- chữ thường cho nhất quán với repository.
-- ═══════════════════════════════════════════════════════════════════════════════


-- ── §1. Ba mốc neo ────────────────────────────────────────────────────────────
-- So với: nhãn mốc trong `trend` của từng card /kpis và /rcm/kpis.
SELECT 'DOANH THU' AS nghiep_vu, CAST(max(date_key) AS varchar) AS moc
FROM fact_thu_ngan;

SELECT 'SAI LỆCH RPA' AS nghiep_vu,
       CAST(max(date(time_doi_soat)) AS varchar) AS moc
FROM fact_ra_soat_ho_so_bhyt
WHERE kq_ra_soat <> 'OK';

SELECT 'RCM — tháng gửi' AS nghiep_vu,
       format_datetime(max(time_gui_ho_so), 'yyyy-MM') AS moc
FROM fact_ra_soat_ho_so_bhyt;

SELECT 'RCM — tháng nhận kết quả' AS nghiep_vu,
       format_datetime(max(time_bhxh_tra_ket_qua), 'yyyy-MM') AS moc
FROM fact_ra_soat_ho_so_bhyt;


-- ── §2. CARD 1 & 2 — doanh thu ngày và lũy kế tháng ───────────────────────────
-- So với: card "Doanh thu hôm nay" và "Doanh thu tháng hiện tại".
-- Lũy kế chặn trên bằng CHÍNH ngày báo cáo, không phải hết tháng.
WITH neo AS (SELECT max(date_key) AS d FROM fact_thu_ngan)
SELECT n.d AS ngay_bao_cao,
       sum(CASE WHEN f.date_key = n.d THEN f.thanh_tien END)            AS doanh_thu_ngay,
       sum(CASE WHEN f.date_key BETWEEN n.d / 100 * 100 + 1 AND n.d
                THEN f.thanh_tien END)                                  AS doanh_thu_thang,
       count_if(f.date_key = n.d)                                       AS so_dong_ngay
FROM fact_thu_ngan f CROSS JOIN neo n
WHERE f.la_doanh_thu
GROUP BY n.d;


-- ── §3. % KẾ HOẠCH — bẫy #4 (kế hoạch chỉ có cấp THÁNG) ───────────────────────
-- So với: phần "% kế hoạch ngày / tháng" trong `trend` của hai card trên.
-- Kế hoạch NGÀY = kế hoạch tháng / số ngày trong tháng. Là XẤP XỈ.
WITH neo AS (SELECT max(date_key) AS d FROM fact_thu_ngan),
     dt AS (
       SELECT sum(CASE WHEN f.date_key = n.d THEN f.thanh_tien END) AS ngay,
              sum(CASE WHEN f.date_key BETWEEN n.d / 100 * 100 + 1 AND n.d
                       THEN f.thanh_tien END)                      AS thang,
              max(n.d) AS d
       FROM fact_thu_ngan f CROSS JOIN neo n
       WHERE f.la_doanh_thu),
     kh AS (
       SELECT sum(k.ke_hoach_doanh_thu) AS ke_hoach
       FROM fact_ke_hoach_doanh_thu k CROSS JOIN neo n
       WHERE k.thang_key = n.d / 100)
SELECT dt.d AS ngay_bao_cao,
       kh.ke_hoach AS ke_hoach_thang,
       day(last_day_of_month(date_parse(CAST(dt.d AS varchar), '%Y%m%d'))) AS so_ngay_thang,
       round(100.0 * dt.ngay
             / (kh.ke_hoach
                / day(last_day_of_month(date_parse(CAST(dt.d AS varchar), '%Y%m%d')))), 1)
            AS pct_ke_hoach_ngay,
       round(100.0 * dt.thang / nullif(kh.ke_hoach, 0), 1) AS pct_ke_hoach_thang
FROM dt CROSS JOIN kh;


-- ── §4. BIỂU ĐỒ THEO GIỜ — /revenue/hourly ────────────────────────────────────
-- So với: từng cột của biểu đồ, và `gio_cao_diem`.
-- Tổng của bảng này PHẢI bằng `doanh_thu_ngay` ở §2 — hai widget cạnh nhau.
WITH neo AS (SELECT max(date_key) AS d FROM fact_thu_ngan)
SELECT t.gio, t.khung_gio,
       coalesce(sum(f.thanh_tien), 0) AS doanh_thu,
       count(f.id_thu_ngan)           AS so_dong
FROM dim_time t
CROSS JOIN neo n
LEFT JOIN fact_thu_ngan f
       ON f.time_key = t.time_key AND f.date_key = n.d AND f.la_doanh_thu
GROUP BY t.gio, t.khung_gio
HAVING coalesce(sum(f.thanh_tien), 0) > 0
ORDER BY t.gio;


-- ── §5. CƠ CẤU THEO ĐỐI TƯỢNG — /revenue/breakdown ────────────────────────────
-- So với: từng miếng của biểu đồ tròn + dải `theo_nhom`.
-- ĐI TỪ DIM, LEFT JOIN sang fact: đối tượng không phát sinh vẫn phải có miếng 0%.
WITH neo AS (SELECT max(date_key) AS d FROM fact_thu_ngan)
SELECT d.doi_tuong_key, d.ten_doi_tuong, d.nhom,
       coalesce(sum(f.thanh_tien), 0) AS doanh_thu,
       round(100.0 * coalesce(sum(f.thanh_tien), 0)
             / nullif(sum(sum(f.thanh_tien)) OVER (), 0), 1) AS ty_le_pct,
       coalesce(sum(f.bhyt_tra), 0) AS bhyt_tra,
       coalesce(sum(f.bncct), 0)    AS bncct,
       coalesce(sum(f.bntt), 0)     AS bntt
FROM dim_doi_tuong_thanh_toan d
CROSS JOIN neo n
LEFT JOIN fact_thu_ngan f
       ON f.doi_tuong_key = d.doi_tuong_key AND f.date_key = n.d AND f.la_doanh_thu
GROUP BY d.doi_tuong_key, d.ten_doi_tuong, d.nhom
ORDER BY doanh_thu DESC;


-- ── §6. BẪY #1 — `la_doanh_thu` lọc đúng chưa ─────────────────────────────────
-- Hai con số dưới đây PHẢI KHÁC NHAU. Bằng nhau nghĩa là mọi phiếu đều là doanh
-- thu — lúc đó hoặc bộ dữ liệu thiếu tạm ứng/hoàn ứng, hoặc cột cờ nạp sai.
WITH neo AS (SELECT max(date_key) AS d FROM fact_thu_ngan)
SELECT f.loai_phieu,
       count(*)             AS so_dong,
       sum(f.thanh_tien)    AS tien,
       bool_or(f.la_doanh_thu)  AS co_ghi_nhan_doanh_thu
FROM fact_thu_ngan f CROSS JOIN neo n
WHERE f.date_key BETWEEN n.d / 100 * 100 + 1 AND n.d
GROUP BY f.loai_phieu
ORDER BY tien DESC;


-- ── §7. CARD 3 — sai lệch RPA, tách theo khoa ─────────────────────────────────
-- So với: card "Sai lệch RPA phát hiện" (value + `theo_khoa`) và tổng của
-- /billing-alerts. Hai chỗ PHẢI bằng nhau — chúng neo cùng một ngày.
WITH neo AS (
  SELECT max(date(time_doi_soat)) AS d
  FROM fact_ra_soat_ho_so_bhyt WHERE kq_ra_soat <> 'OK')
SELECT f.ma_phong_ban, coalesce(p.ten_phong_ban, f.ma_phong_ban) AS ten_phong_ban,
       sum(f.so_tien_rui_ro) AS rui_ro,
       sum(f.tong_chi)       AS tong_chi,
       round(100.0 * sum(f.so_tien_rui_ro) / nullif(sum(f.tong_chi), 0), 2) AS ty_le_lech,
       count(*)              AS so_ho_so
FROM fact_ra_soat_ho_so_bhyt f
CROSS JOIN neo n
LEFT JOIN dim_phong_ban p ON p.ma_phong_ban = f.ma_phong_ban
WHERE f.kq_ra_soat <> 'OK' AND date(f.time_doi_soat) = n.d
GROUP BY f.ma_phong_ban, p.ten_phong_ban
ORDER BY rui_ro DESC;


-- ── §8. CARD 4 + /rcm/kpis — ba chỉ số, HAI MẪU SỐ khác nhau ──────────────────
-- clean claim → mẫu số là hồ sơ ĐÃ GỬI    (đo chất lượng nhập liệu nội bộ)
-- denial · A/R → mẫu số là hồ sơ ĐÃ CÓ KẾT QUẢ (chỉ BHXH mới từ chối được)
-- Lấy chung một mẫu số là chỗ làm denial rate "cải thiện" mỗi khi nộp thêm hồ sơ.
SELECT format_datetime(f.time_gui_ho_so, 'yyyy-MM') AS thang_gui,
       count(*)                     AS ho_so_da_gui,
       count_if(f.lan_nop_dau)      AS sach_lan_dau,
       round(100.0 * count_if(f.lan_nop_dau) / count(*), 1) AS clean_claim_pct
FROM fact_ra_soat_ho_so_bhyt f
WHERE f.time_gui_ho_so IS NOT NULL
GROUP BY format_datetime(f.time_gui_ho_so, 'yyyy-MM')
ORDER BY 1 DESC LIMIT 2;

SELECT format_datetime(f.time_bhxh_tra_ket_qua, 'yyyy-MM') AS thang_ket_qua,
       count(*)                                      AS ho_so_co_ket_qua,
       count_if(f.trang_thai_hien_tai = 'CHAP_NHAN') AS chap_nhan,
       count_if(f.trang_thai_hien_tai = 'TU_CHOI')   AS tu_choi,
       round(100.0 * count_if(f.trang_thai_hien_tai = 'TU_CHOI') / count(*), 1)
            AS denial_pct,
       round(avg(date_diff('day', f.time_gui_ho_so, f.time_bhxh_tra_ket_qua)), 1)
            AS days_in_ar,
       max(date_diff('day', f.time_gui_ho_so, f.time_bhxh_tra_ket_qua)) AS ar_max
FROM fact_ra_soat_ho_so_bhyt f
WHERE f.time_bhxh_tra_ket_qua IS NOT NULL AND f.time_gui_ho_so IS NOT NULL
GROUP BY format_datetime(f.time_bhxh_tra_ket_qua, 'yyyy-MM')
ORDER BY 1 DESC LIMIT 2;


-- ── §9. /insurance-claims — hồ sơ chưa hoàn tất, chờ lâu nhất lên đầu ─────────
-- So với: bảng "Hồ sơ BHYT đang xử lý" + dải chip `theo_trang_thai`.
WITH neo AS (
  SELECT date_trunc('month', max(time_doi_soat)) AS m FROM fact_ra_soat_ho_so_bhyt)
SELECT f.ma_ho_so, b.ten_benh_nhan,
       f.ma_benh_chinh || ' - ' || i.ma_benh_icd10_ten AS ten_benh,
       f.bhxh_de_nghi_tt, f.trang_thai_hien_tai, s.mo_ta_trang_thai,
       f.kq_ra_soat, f.loi_rpa AS ly_do,
       date_diff('day', f.time_gui_ho_so, localtimestamp) AS ngay_cho
FROM fact_ra_soat_ho_so_bhyt f
CROSS JOIN neo n
LEFT JOIN dim_benh_nhan b ON b.ma_benh_nhan = f.ma_benh_nhan
LEFT JOIN dim_ma_benh_icd10 i ON i.ma_benh_icd10 = f.ma_benh_chinh
LEFT JOIN dim_trang_thai_hs_bhyt s ON s.ma_trang_thai_bhyt = f.trang_thai_hien_tai
WHERE f.trang_thai_hien_tai <> 'CHAP_NHAN'
  AND date_trunc('month', f.time_doi_soat) = n.m
ORDER BY f.time_gui_ho_so ASC NULLS LAST, f.ma_ho_so
LIMIT 20;


-- ── §9b. /kpis/detail?card=doi_soat_bhyt — hồ sơ ĐÃ CÓ KẾT QUẢ ───────────────
-- So với: drawer mở từ card "Đối soát BHYT". `ty_le_chap_nhan` ở đây PHẢI bằng
-- `gia_tri_card` của drawer VÀ bằng value của card.
--
-- ⚠️ TẬP NÀY GẦN NHƯ BÙ VỚI /insurance-claims (§9): bảng kia lọc hồ sơ CHƯA hoàn
-- tất, bảng này lọc hồ sơ ĐÃ có kết quả. Hai bên chỉ giao ở phần TỪ CHỐI — nên
-- tổng hai bảng KHÁC tổng số hồ sơ, và đó là đúng.
WITH neo AS (
  SELECT format_datetime(max(time_bhxh_tra_ket_qua), 'yyyy-MM') AS m
  FROM fact_ra_soat_ho_so_bhyt)
SELECT count(*)                                                AS tong,
       count_if(f.trang_thai_hien_tai = 'CHAP_NHAN')           AS chap_nhan,
       count_if(f.trang_thai_hien_tai = 'TU_CHOI')             AS tu_choi,
       round(100.0 * count_if(f.trang_thai_hien_tai = 'CHAP_NHAN') / count(*), 1)
                                                               AS ty_le_chap_nhan,
       sum(f.bhxh_de_nghi_tt)                                  AS tong_de_nghi,
       round(avg(date_diff('day', f.time_gui_ho_so, f.time_bhxh_tra_ket_qua)), 1)
                                                               AS ngay_cho_tb
FROM fact_ra_soat_ho_so_bhyt f
CROSS JOIN neo n
WHERE f.time_bhxh_tra_ket_qua IS NOT NULL
  AND format_datetime(f.time_bhxh_tra_ket_qua, 'yyyy-MM') = n.m;

-- Hồ sơ BỊ TỪ CHỐI — dòng nằm đầu drawer (sắp TỪ CHỐI lên trước).
WITH neo AS (
  SELECT format_datetime(max(time_bhxh_tra_ket_qua), 'yyyy-MM') AS m
  FROM fact_ra_soat_ho_so_bhyt)
SELECT f.ma_ho_so, b.ten_benh_nhan, f.ma_phong_ban, f.bhxh_de_nghi_tt,
       f.so_tien_rui_ro, f.loi_rpa,
       date_diff('day', f.time_gui_ho_so, f.time_bhxh_tra_ket_qua) AS ngay_cho
FROM fact_ra_soat_ho_so_bhyt f
CROSS JOIN neo n
LEFT JOIN dim_benh_nhan b ON b.ma_benh_nhan = f.ma_benh_nhan
WHERE f.trang_thai_hien_tai = 'TU_CHOI'
  AND format_datetime(f.time_bhxh_tra_ket_qua, 'yyyy-MM') = n.m
ORDER BY f.time_bhxh_tra_ket_qua DESC;


-- ── §10. BẪY #2 — chi phí ≠ doanh thu ─────────────────────────────────────────
-- Hai con số dưới đây KHÁC NHAU LÀ ĐÚNG, và chính khoảng chênh là thứ card RPA
-- nói tới. Bằng nhau nghĩa là mọi chi phí đều đã thu xong — với bệnh viện đang
-- có ca nội trú chưa quyết toán thì đó là dấu hiệu dữ liệu sai, không phải may mắn.
WITH neo AS (SELECT max(date_key) AS d FROM fact_thu_ngan)
SELECT 'CHI PHÍ phát sinh (fact_chi_dinh_dich_vu)' AS nguon,
       sum(c.thanh_tien) AS tien
FROM fact_chi_dinh_dich_vu c CROSS JOIN neo n
WHERE c.date_key BETWEEN n.d / 100 * 100 + 1 AND n.d
UNION ALL
SELECT 'DOANH THU thực thu (fact_thu_ngan)', sum(f.thanh_tien)
FROM fact_thu_ngan f CROSS JOIN neo n
WHERE f.la_doanh_thu AND f.date_key BETWEEN n.d / 100 * 100 + 1 AND n.d;


-- ═══════════════════════════════════════════════════════════════════════════════
-- §11. BẤT BIẾN — SÁU CÂU DƯỚI ĐÂY PHẢI TRẢ 0 DÒNG
-- Ra dòng nào là có lỗi THẬT, không phải cảnh báo phong cách.
-- ═══════════════════════════════════════════════════════════════════════════════

-- 11a. Bẫy #3 — năm cột tiền phải cộng đúng.
SELECT 'a. thanh_tien <> bhyt_tra + bncct + bntt' AS loi, id_thu_ngan,
       thanh_tien, bhyt_tra, bncct, bntt
FROM fact_thu_ngan
WHERE abs(thanh_tien - bhyt_tra - bncct - bntt) > 0.5
   OR abs(bn_tra - bncct - bntt) > 0.5;

-- 11b. Cột DẪN XUẤT `la_doanh_thu` trôi khỏi `loai_phieu`.
SELECT 'b. la_doanh_thu lệch loai_phieu' AS loi, id_thu_ngan, loai_phieu, la_doanh_thu
FROM fact_thu_ngan
WHERE la_doanh_thu <> (loai_phieu = 'Thu tiền');

-- 11c. Bẫy #5 — tiền rủi ro có giá trị ở hồ sơ đã rà soát SẠCH.
SELECT 'c. so_tien_rui_ro không khớp kq_ra_soat' AS loi, ma_ho_so, kq_ra_soat,
       so_tien_rui_ro
FROM fact_ra_soat_ho_so_bhyt
WHERE (so_tien_rui_ro IS NOT NULL) <> (kq_ra_soat <> 'OK');

-- 11d. Mốc thời gian của accumulating snapshot phải khớp trạng thái.
SELECT 'd. mốc thời gian lệch trạng thái hồ sơ' AS loi, f.ma_ho_so,
       f.trang_thai_hien_tai, f.time_gui_ho_so, f.time_bhxh_tra_ket_qua
FROM fact_ra_soat_ho_so_bhyt f
JOIN dim_trang_thai_hs_bhyt s ON s.ma_trang_thai_bhyt = f.trang_thai_hien_tai
WHERE (f.time_gui_ho_so IS NOT NULL) <> (f.trang_thai_hien_tai <> 'CHUA_GUI')
   OR (f.time_bhxh_tra_ket_qua IS NOT NULL) <> s.la_ket_qua_cuoi
   OR f.time_bhxh_tra_ket_qua <= f.time_gui_ho_so;

-- 11e. SCD2 — mỗi đợt đúng MỘT phiên bản hiện hành.
SELECT 'e. đợt điều trị không đúng 1 phiên bản is_current' AS loi,
       luot_dieu_tri_id, count_if(is_current) AS so_hien_hanh
FROM dim_dot_dieu_tri
GROUP BY luot_dieu_tri_id
HAVING count_if(is_current) <> 1;

-- 11f. Khoá ngoại treo + khoá ghép trùng. Gộp một câu vì cách xử lý giống nhau:
-- nạp lại đúng bảng dim thiếu, hoặc sửa bộ sinh.
SELECT 'f1. fact_thu_ngan.ma_dich_vu treo' AS loi, CAST(count(*) AS varchar) AS so_dong
FROM fact_thu_ngan f
LEFT JOIN dim_dich_vu_vien_phi d ON d.ma_dich_vu = f.ma_dich_vu
WHERE f.ma_dich_vu IS NOT NULL AND d.ma_dich_vu IS NULL
HAVING count(*) > 0
UNION ALL
SELECT 'f2. fact_thu_ngan.time_key ↛ dim_time', CAST(count(*) AS varchar)
FROM fact_thu_ngan f
LEFT JOIN dim_time t ON t.time_key = f.time_key
WHERE f.time_key IS NOT NULL AND t.time_key IS NULL
HAVING count(*) > 0
UNION ALL
SELECT 'f3. fact_ra_soat.ma_benh_chinh ↛ dim_ma_benh_icd10', CAST(count(*) AS varchar)
FROM fact_ra_soat_ho_so_bhyt f
LEFT JOIN dim_ma_benh_icd10 i ON i.ma_benh_icd10 = f.ma_benh_chinh
WHERE f.ma_benh_chinh IS NOT NULL AND i.ma_benh_icd10 IS NULL
HAVING count(*) > 0
UNION ALL
SELECT 'f4. khoá ghép fact_ke_hoach_doanh_thu bị trùng', CAST(count(*) AS varchar)
FROM (SELECT thang_key, ma_phong_ban FROM fact_ke_hoach_doanh_thu
      GROUP BY thang_key, ma_phong_ban HAVING count(*) > 1)
HAVING count(*) > 0;
