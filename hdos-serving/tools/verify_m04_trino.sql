-- ═══════════════════════════════════════════════════════════════════════════════
-- ĐỐI CHIẾU TAY M04 — Phẫu thuật & Gây mê      (cập nhật 28/07/2026 · BẢNG PHẲNG)
-- ═══════════════════════════════════════════════════════════════════════════════
--
-- Mỗi con số trên màn hình M04 phải dò ngược được tới dòng dữ liệu sinh ra nó.
-- Chạy file này rồi so từng mục với API — LỆCH LÀ CÓ LỖI, §16 chỉ ra lỗi ở đâu.
--
-- CHẠY TRÊN .60:
--     docker cp tools/verify_m04_trino.sql trino:/tmp/
--     docker exec -i trino trino --server localhost:8080 \
--         --catalog hdos_silver --schema hdos_silver \
--         --timezone Asia/Ho_Chi_Minh -f /tmp/verify_m04_trino.sql
--
-- API: http://192.168.100.60:8000/api/v1/m04/{kpis,operating-rooms,surgeries,supplies}
--
-- ═══════════════════════════════════════════════════════════════════════════════
-- ⚠️⚠️ ĐỌC TRƯỚC TIÊN — `fact_phau_thuat` LÀ BẢNG PHẲNG
-- ═══════════════════════════════════════════════════════════════════════════════
--
-- Từ 28/07/2026, HẠT của bảng là **1 VẬT TƯ × 1 CA MỔ**, không phải 1 ca mổ.
-- Mọi thông tin ca mổ và vật tư tiêu hao ghim vào MỘT bản ghi, không tách bảng con.
--
--     281 dòng  =  46 ca mổ  ×  ~6 loại vật tư mỗi ca
--
-- `ca_phau_thuat_id` KHÔNG CÒN DUY NHẤT. 22 cột cấp ca LẶP LẠI y hệt trên mọi
-- dòng của cùng một ca. Bốn cách viết sai kèm hậu quả:
--
--     count(*)                        → 281, KHÔNG phải 46
--     avg(thời gian mổ)               → lệch: ca nhiều vật tư bị cân nặng hơn
--     count_if(ma_tt_tai_bien <> 0)   → đếm thừa gấp số vật tư của ca đó
--     sum(...) trên cột cấp ca        → nhân lên ~6 lần
--
-- ⇒ MỌI truy vấn cấp CA phải đi qua CTE `ca` (khử trùng lặp bằng DISTINCT).
--   CHỈ truy vấn về VẬT TƯ mới đọc thẳng `fact_phau_thuat`.
--
-- Khối `WITH ca AS (SELECT DISTINCT …)` lặp lại ở gần như mọi mục bên dưới —
-- đó chính là cái giá phải trả của bảng phẳng, và nó cố ý hiện ra để không ai
-- quên. Repository của backend làm y hệt: `m04/common/repository.py::bang_ca()`.
--
-- ═══════════════════════════════════════════════════════════════════════════════
-- BẢN ĐỒ BẢNG & HẠT
-- ═══════════════════════════════════════════════════════════════════════════════
--
--   fact_phau_thuat         1 dòng = 1 VẬT TƯ × 1 CA   PK ghép (ca, ma_vtth) ⚠️
--   ├── 22 cột cấp ca (lặp lại)
--   └── ma_vtth_phong_mo · dvt · so_luong_vtth      ← phần làm bảng thành phẳng
--   fact_vat_tu_phau_thuat  1 dòng = 1 vật tư × 1 ca   (TRÙNG dữ liệu, chờ gỡ)
--   dim_phong_mo · dim_dich_vu (PK `ma_dv_phau_thuat` ⚠️) · dim_trang_thai_phong_mo
--   dim_tai_bien (0=Không) · dim_tu_vong (0=Không) · dim_nhan_vien · dim_dvt
--
-- ═══════════════════════════════════════════════════════════════════════════════
-- SÁU CÁI BẪY KHÁC
-- ═══════════════════════════════════════════════════════════════════════════════
--
-- 1. MÚI GIỜ — cột time_* là timestamp KHÔNG zone, mang giờ ĐỊA PHƯƠNG; CLI mặc
--    định UTC. Thiếu `--timezone Asia/Ho_Chi_Minh` là quanh nửa đêm lệch API 7h.
-- 2. NGÀY BÁO CÁO neo `max(date(time_bat_dau_phau_thuat))`, KHÔNG `current_date`:
--    ingest nạp theo lô, lọc cứng current_date thì cả màn hình ra 0 mà không biết
--    là "chưa có ca mổ" hay "chưa nạp dữ liệu".
-- 3. TAI BIẾN / TỬ VONG mã `0 = "Không"` ⇒ MỌI ca có giá trị. Đếm `<> 0`, KHÔNG
--    `IS NOT NULL` — viết IS NOT NULL là ra 100% ca tai biến, không dấu hiệu gì.
-- 4. LỆCH TÊN CỘT: `fact.ma_dich_vu` → `dim_dich_vu.ma_dv_phau_thuat`. Sai là ra
--    0 dòng chứ không báo lỗi.
-- 5. PHÒNG KHÔNG CÓ CA NÀO trong ngày → trạng thái NULL → phải `coalesce` về
--    'Sẵn sàng'. Bỏ qua thì tổng các nhóm nhỏ hơn số phòng (bug 28/07: card hiện
--    "8 phòng" kèm "đang mổ 2 · vệ sinh 2 · sẵn sàng 2" = 6).
-- 6. `time_tieu_chuan_phau_thuat` là NGƯỠNG CAM KẾT (phút), KHÔNG phải số đo.
--
-- ═══════════════════════════════════════════════════════════════════════════════


-- ══ §1. NGÀY BÁO CÁO + kiểm độ nở của bảng phẳng ═════════════════════════════
--    `so_dong / so_ca` = số vật tư trung bình mỗi ca. Bằng 1.0 nghĩa là bảng chưa
--    được làm phẳng (hoặc chưa ca nào có vật tư).
SELECT CAST(max(date(time_bat_dau_phau_thuat)) AS varchar) AS ngay_neo,
       CAST(min(date(time_bat_dau_phau_thuat)) AS varchar) AS ngay_cu_nhat,
       count(*)                                            AS so_dong_phang,
       count(DISTINCT ca_phau_thuat_id)                    AS so_ca_that,
       round(1.0 * count(*) / count(DISTINCT ca_phau_thuat_id), 1) AS vat_tu_moi_ca
FROM fact_phau_thuat;


-- ══ §2. Card "Số phòng mổ" + ĐỐI CHIẾU CARD ↔ BẢNG ═══════════════════════════
--    So với: /kpis card[0] và chuỗi trend của nó.
--    ⚠️ BẤT BIẾN: `tong_kiem` PHẢI bằng `so_phong_mo`. Lệch = có phòng rơi khỏi
--    mọi nhóm, gần như luôn do quên coalesce NULL (bẫy 5).
WITH ca AS (
    SELECT DISTINCT ca_phau_thuat_id, ma_phong_mo, ma_trang_thai_phong_mo,
           time_bat_dau_phau_thuat, time_ket_thuc_phau_thuat
    FROM fact_phau_thuat),
ngay AS (SELECT max(date(time_bat_dau_phau_thuat)) AS d FROM ca),
hom_nay AS (
    SELECT c.ma_phong_mo, c.ma_trang_thai_phong_mo,
           row_number() OVER (PARTITION BY c.ma_phong_mo
                              ORDER BY c.time_bat_dau_phau_thuat DESC) AS rn,
           count_if(c.time_ket_thuc_phau_thuat IS NULL)
               OVER (PARTITION BY c.ma_phong_mo) AS so_dang_mo
    FROM ca c, ngay WHERE date(c.time_bat_dau_phau_thuat) = ngay.d),
phong AS (
    -- Ca chưa đóng THẮNG mã trạng thái: mã là ảnh chụp lúc ghi ca, ca chưa đóng
    -- là sự thật hiện tại. Lệch nhau khi điều dưỡng quên bấm kết thúc.
    SELECT p.ma_phong_mo,
           CASE WHEN h.so_dang_mo > 0 THEN 3 ELSE h.ma_trang_thai_phong_mo END AS ma_tt
    FROM dim_phong_mo p
    LEFT JOIN hom_nay h ON h.ma_phong_mo = p.ma_phong_mo AND h.rn = 1)
SELECT (SELECT count(*) FROM dim_phong_mo)  AS so_phong_mo,
       count_if(ma_tt = 3)                  AS dang_mo,
       count_if(ma_tt = 1)                  AS ve_sinh,
       count_if(ma_tt = 2 OR ma_tt IS NULL) AS san_sang,
       count(*)                             AS tong_kiem,
       CASE WHEN count(*) = (SELECT count(*) FROM dim_phong_mo)
            THEN 'OK' ELSE 'LECH - co phong roi khoi moi nhom' END AS bat_bien
FROM phong;


-- ══ §3. Trạng thái TỪNG phòng mổ ═════════════════════════════════════════════
--    So với: /operating-rooms
--    Ưu tiên: ca chưa đóng → Đang mổ · còn lại lấy ca gần nhất · không ca → Sẵn sàng.
--    Cột dịch vụ/bác sĩ/thời gian CHỈ lấy từ ca ĐANG MỔ — điền ca vừa xong vào đó
--    thì màn hình báo phòng đang mổ trong khi nó đang lau dọn.
--    `con_lai_phut` ÂM = ca đã quá giờ chuẩn. Đó chính là thứ cần nhìn thấy.
WITH ca AS (
    SELECT DISTINCT ca_phau_thuat_id, ma_phong_mo, ma_trang_thai_phong_mo,
           ten_dich_vu, bac_si_pt,
           time_bat_dau_phau_thuat, time_ket_thuc_phau_thuat, time_tieu_chuan_phau_thuat
    FROM fact_phau_thuat),
ngay AS (SELECT max(date(time_bat_dau_phau_thuat)) AS d FROM ca),
hom_nay AS (SELECT c.* FROM ca c, ngay WHERE date(c.time_bat_dau_phau_thuat) = ngay.d),
dang_mo AS (SELECT * FROM (SELECT h.*, row_number() OVER (PARTITION BY h.ma_phong_mo
                ORDER BY h.time_bat_dau_phau_thuat DESC) AS rn
              FROM hom_nay h WHERE h.time_ket_thuc_phau_thuat IS NULL) WHERE rn = 1),
gan_nhat AS (SELECT * FROM (SELECT h.*, row_number() OVER (PARTITION BY h.ma_phong_mo
                ORDER BY h.time_bat_dau_phau_thuat DESC) AS rn
              FROM hom_nay h) WHERE rn = 1)
SELECT p.ma_phong_mo, p.ten_phong_mo,
       coalesce(tt.ten_trang_thai_phong_mo, 'Sẵn sàng') AS trang_thai,
       dm.ca_phau_thuat_id  AS ca_dang_mo,
       dm.ten_dich_vu       AS dich_vu_dang_thuc_hien,
       nv.ten_nhan_vien     AS bac_si_chinh,
       dm.time_bat_dau_phau_thuat AS bat_dau,
       dm.time_tieu_chuan_phau_thuat AS chuan_phut,
       date_diff('minute', dm.time_bat_dau_phau_thuat, now()) AS da_mo_phut,
       dm.time_tieu_chuan_phau_thuat
           - date_diff('minute', dm.time_bat_dau_phau_thuat, now()) AS con_lai_phut
FROM dim_phong_mo p
LEFT JOIN dang_mo  dm ON dm.ma_phong_mo = p.ma_phong_mo
LEFT JOIN gan_nhat gn ON gn.ma_phong_mo = p.ma_phong_mo
LEFT JOIN dim_trang_thai_phong_mo tt
       ON tt.ma_trang_thai_phong_mo = CASE WHEN dm.ca_phau_thuat_id IS NOT NULL THEN 3
                                           ELSE gn.ma_trang_thai_phong_mo END
LEFT JOIN dim_nhan_vien nv ON nv.ma_nhan_vien = dm.bac_si_pt
ORDER BY p.ma_phong_mo;


-- ══ §4. Card "Ca mổ hôm nay" — đã thực hiện / tổng ═══════════════════════════
--    So với: /kpis card[1] (chuỗi "5/7").
--    ⚠️ Bỏ DISTINCT ở CTE là ra "31/43" thay vì "5/7".
--    ⚠️ "Tổng ca THEO LỊCH" của spec CHƯA CÓ NGUỒN — mẫu số đây là ca ĐÃ BẮT ĐẦU,
--    không phải tiến độ so với lịch mổ.
WITH ca AS (
    SELECT DISTINCT ca_phau_thuat_id, time_bat_dau_phau_thuat, time_ket_thuc_phau_thuat
    FROM fact_phau_thuat)
SELECT count_if(time_ket_thuc_phau_thuat IS NOT NULL) AS da_thuc_hien,
       count_if(time_ket_thuc_phau_thuat IS NULL)     AS dang_mo,
       count(*)                                       AS tong_ca_da_bat_dau
FROM ca
WHERE date(time_bat_dau_phau_thuat) = (SELECT max(date(time_bat_dau_phau_thuat)) FROM ca);


-- ══ §5. Danh sách ca mổ hôm nay ══════════════════════════════════════════════
--    So với: /surgeries — phải ra ĐÚNG 7 dòng, không phải 41.
--    Ekip = 3 vai trò spec yêu cầu. `qua_gio_phut` > 0 = ca kéo dài quá chuẩn.
WITH ca AS (
    SELECT DISTINCT ca_phau_thuat_id, benh_nhan_ma, benh_nhan_ten, ma_phong_mo,
           ten_dich_vu, phuong_phap_pttt, phuong_phap_vo_cam,
           bac_si_pt, bac_si_gay_me, dieu_duong,
           time_bat_dau_phau_thuat, time_ket_thuc_phau_thuat, time_tieu_chuan_phau_thuat,
           ma_tt_tai_bien, ma_tinh_trang_tv
    FROM fact_phau_thuat)
SELECT f.ca_phau_thuat_id,
       f.time_bat_dau_phau_thuat  AS bat_dau,
       f.time_ket_thuc_phau_thuat AS ket_thuc,
       CASE WHEN f.time_ket_thuc_phau_thuat IS NULL THEN 'Đang mổ'
            ELSE 'Đã kết thúc' END AS trang_thai,
       f.benh_nhan_ma, f.benh_nhan_ten,
       f.ten_dich_vu, f.phuong_phap_pttt, f.phuong_phap_vo_cam,
       pm.ten_phong_mo,
       bs.ten_nhan_vien AS bac_si_chinh,
       gm.ten_nhan_vien AS bac_si_gay_me,
       dd.ten_nhan_vien AS dieu_duong,
       date_diff('minute', f.time_bat_dau_phau_thuat,
                           f.time_ket_thuc_phau_thuat) AS thuc_te_phut,
       f.time_tieu_chuan_phau_thuat                    AS chuan_phut,
       date_diff('minute', f.time_bat_dau_phau_thuat,
                           f.time_ket_thuc_phau_thuat)
           - f.time_tieu_chuan_phau_thuat              AS qua_gio_phut,
       tb.mo_ta_tt_tai_bien   AS tai_bien,
       tv.mo_ta_tinh_trang_tv AS tu_vong
FROM ca f
LEFT JOIN dim_nhan_vien bs ON bs.ma_nhan_vien     = f.bac_si_pt
LEFT JOIN dim_nhan_vien gm ON gm.ma_nhan_vien     = f.bac_si_gay_me
LEFT JOIN dim_nhan_vien dd ON dd.ma_nhan_vien     = f.dieu_duong
LEFT JOIN dim_phong_mo  pm ON pm.ma_phong_mo      = f.ma_phong_mo
LEFT JOIN dim_tai_bien  tb ON tb.ma_tt_tai_bien   = f.ma_tt_tai_bien
LEFT JOIN dim_tu_vong   tv ON tv.ma_tinh_trang_tv = f.ma_tinh_trang_tv
WHERE date(f.time_bat_dau_phau_thuat)
      = (SELECT max(date(time_bat_dau_phau_thuat)) FROM ca)
ORDER BY f.time_bat_dau_phau_thuat DESC;


-- ══ §6. Card "Tai biến" + danh sách ══════════════════════════════════════════
--    So với: /kpis card[2] · /surgeries?loai=tai_bien
--    ⚠️ HAI lỗi cùng lúc nếu đọc thẳng bảng phẳng: `<> 0` (bẫy 3) VÀ nhân dòng.
WITH ca AS (
    SELECT DISTINCT ca_phau_thuat_id, benh_nhan_ma, benh_nhan_ten, ten_dich_vu,
           bac_si_pt, bac_si_gay_me, dieu_duong,
           time_bat_dau_phau_thuat, ma_tt_tai_bien
    FROM fact_phau_thuat)
SELECT tb.mo_ta_tt_tai_bien AS loai_tai_bien,
       f.ca_phau_thuat_id, f.benh_nhan_ma, f.benh_nhan_ten, f.ten_dich_vu,
       bs.ten_nhan_vien AS bac_si_chinh,
       gm.ten_nhan_vien AS bac_si_gay_me,
       dd.ten_nhan_vien AS dieu_duong,
       f.time_bat_dau_phau_thuat
FROM ca f
JOIN      dim_tai_bien  tb ON tb.ma_tt_tai_bien = f.ma_tt_tai_bien
LEFT JOIN dim_nhan_vien bs ON bs.ma_nhan_vien   = f.bac_si_pt
LEFT JOIN dim_nhan_vien gm ON gm.ma_nhan_vien   = f.bac_si_gay_me
LEFT JOIN dim_nhan_vien dd ON dd.ma_nhan_vien   = f.dieu_duong
WHERE f.ma_tt_tai_bien <> 0
  AND date(f.time_bat_dau_phau_thuat)
      = (SELECT max(date(time_bat_dau_phau_thuat)) FROM ca)
ORDER BY f.time_bat_dau_phau_thuat;


-- ══ §7. Card "Tử vong" + danh sách ═══════════════════════════════════════════
--    So với: /kpis card[3] · /surgeries?loai=tu_vong
--    Bỏ điều kiện `date(...)` để xem TOÀN KỲ — tỷ lệ thật ~0,3%, một ngày thường 0 ca.
WITH ca AS (
    SELECT DISTINCT ca_phau_thuat_id, benh_nhan_ma, benh_nhan_ten, ten_dich_vu,
           bac_si_pt, time_bat_dau_phau_thuat, ma_tt_tai_bien, ma_tinh_trang_tv
    FROM fact_phau_thuat)
SELECT tv.mo_ta_tinh_trang_tv AS tinh_trang,
       tb.mo_ta_tt_tai_bien   AS tai_bien_kem_theo,
       f.ca_phau_thuat_id, f.benh_nhan_ma, f.benh_nhan_ten, f.ten_dich_vu,
       bs.ten_nhan_vien AS bac_si_chinh,
       f.time_bat_dau_phau_thuat
FROM ca f
JOIN      dim_tu_vong   tv ON tv.ma_tinh_trang_tv = f.ma_tinh_trang_tv
LEFT JOIN dim_tai_bien  tb ON tb.ma_tt_tai_bien   = f.ma_tt_tai_bien
LEFT JOIN dim_nhan_vien bs ON bs.ma_nhan_vien     = f.bac_si_pt
WHERE f.ma_tinh_trang_tv <> 0
  AND date(f.time_bat_dau_phau_thuat)
      = (SELECT max(date(time_bat_dau_phau_thuat)) FROM ca)
ORDER BY f.time_bat_dau_phau_thuat;


-- ══ §8. Tỷ lệ tai biến / tử vong — NGÀY BÁO CÁO vs TOÀN KỲ ═══════════════════
--    ⚠️ MẪU SỐ NHỎ là bẫy lớn nhất: 7 ca mà 5 tai biến ra 71% — không so được với
--    chuẩn ngành (~2–4%). Luôn đọc kèm `tong_ca`, dùng tỷ lệ TOÀN KỲ để đánh giá.
--    ⚠️ Thiếu DISTINCT thì cả tử số lẫn mẫu số đều nhân lên — tỷ lệ trông vẫn
--    "hợp lý" nên KHÔNG có dấu hiệu gì báo là đang sai.
WITH ca AS (
    SELECT DISTINCT ca_phau_thuat_id, time_bat_dau_phau_thuat,
           ma_tt_tai_bien, ma_tinh_trang_tv
    FROM fact_phau_thuat)
SELECT 'ngày báo cáo' AS pham_vi,
       count(*)                        AS tong_ca,
       count_if(ma_tt_tai_bien <> 0)   AS so_tai_bien,
       count_if(ma_tinh_trang_tv <> 0) AS so_tu_vong,
       round(100.0 * count_if(ma_tt_tai_bien <> 0)   / nullif(count(*), 0), 1) AS ty_le_tai_bien_pct,
       round(100.0 * count_if(ma_tinh_trang_tv <> 0) / nullif(count(*), 0), 1) AS ty_le_tu_vong_pct
FROM ca
WHERE date(time_bat_dau_phau_thuat) = (SELECT max(date(time_bat_dau_phau_thuat)) FROM ca)
UNION ALL
SELECT 'toàn kỳ', count(*),
       count_if(ma_tt_tai_bien <> 0),
       count_if(ma_tinh_trang_tv <> 0),
       round(100.0 * count_if(ma_tt_tai_bien <> 0)   / nullif(count(*), 0), 1),
       round(100.0 * count_if(ma_tinh_trang_tv <> 0) / nullif(count(*), 0), 1)
FROM ca;


-- ══ §9. Thời gian mổ THỰC TẾ vs CHUẨN, theo dịch vụ ══════════════════════════
--    ⚠️ ĐÂY LÀ MỤC DỄ SAI NHẤT: `avg()` trên bảng phẳng thì ca dùng 8 vật tư được
--    tính 8 lần còn ca dùng 3 vật tư chỉ 3 lần — trung bình bị CÂN LỆCH theo số
--    vật tư, ra một con số trông rất bình thường mà sai.
--    Chỉ tính ca ĐÃ ĐÓNG — ca đang mổ chưa có thời lượng.
WITH ca AS (
    SELECT DISTINCT ca_phau_thuat_id, ten_dich_vu, time_bat_dau_phau_thuat,
           time_ket_thuc_phau_thuat, time_tieu_chuan_phau_thuat
    FROM fact_phau_thuat)
SELECT ten_dich_vu,
       count(*) AS so_ca,
       round(avg(date_diff('minute', time_bat_dau_phau_thuat,
                                     time_ket_thuc_phau_thuat)), 1) AS tb_thuc_te_phut,
       max(time_tieu_chuan_phau_thuat) AS chuan_phut,
       count_if(date_diff('minute', time_bat_dau_phau_thuat,
                                    time_ket_thuc_phau_thuat)
                > time_tieu_chuan_phau_thuat) AS so_ca_qua_chuan
FROM ca
WHERE time_ket_thuc_phau_thuat IS NOT NULL
GROUP BY ten_dich_vu
ORDER BY count(*) DESC;


-- ══ §10. Vật tư phòng mổ — kiểm kê tự động ═══════════════════════════════════
--    So với: /supplies
--
--    ĐÂY LÀ TIÊU HAO, KHÔNG PHẢI TỒN KHO. Mức tồn thuộc M07.
--
--    ✅ MỤC NÀY ĐỌC THẲNG BẢNG PHẲNG — không cần DISTINCT, không cần join bảng
--    con: sau khi làm phẳng, vật tư và ngày ca mổ đã nằm CÙNG MỘT DÒNG. Đây là
--    cái lợi thật sự của bảng phẳng, và là mục duy nhất đơn giản hơn trước.
--    Ca không dùng vật tư có `ma_vtth_phong_mo` NULL ⇒ phải lọc ra.
--
--    `so_ca` đi kèm `so_luong`: "45 miếng gạc" chỉ đọc được khi biết nó rải trên
--    bao nhiêu ca. Nhảy vọt số lượng mà số ca không đổi (1 ca dùng 200 miếng) là
--    dấu hiệu khác hẳn với cả hai cùng tăng.
SELECT f.ma_vtth_phong_mo AS ma_vat_tu,
       max(vt.ten_vat_tu)                 AS ten_vat_tu,
       max(vt.nhom_vat_tu)                AS nhom_vat_tu,
       max(dv.dvt_ten)                    AS don_vi,
       CAST(sum(f.so_luong_vtth) AS integer) AS so_luong,
       count(DISTINCT f.ca_phau_thuat_id) AS so_ca,
       round(sum(f.so_luong_vtth) / count(DISTINCT f.ca_phau_thuat_id), 1) AS tb_moi_ca
FROM fact_phau_thuat f
LEFT JOIN dim_vat_tu vt ON vt.ma_vat_tu = f.ma_vtth_phong_mo
LEFT JOIN dim_dvt    dv ON dv.dvt_ma    = f.dvt
WHERE f.ma_vtth_phong_mo IS NOT NULL
  AND date(f.time_bat_dau_phau_thuat)
      = (SELECT max(date(time_bat_dau_phau_thuat)) FROM fact_phau_thuat)
GROUP BY f.ma_vtth_phong_mo
ORDER BY sum(f.so_luong_vtth) DESC;


-- ══ §11. Trọn một ca mổ — 22 cột cấp ca + mọi vật tư ═════════════════════════
--    Chính là thứ bảng phẳng sinh ra để làm: MỘT câu, không join, thấy hết.
--    Các cột cấp ca lặp lại y hệt trên mọi dòng — đó là bằng chứng bảng đã phẳng.
SELECT ca_phau_thuat_id, benh_nhan_ten, ten_dich_vu, phuong_phap_pttt,
       ma_phong_mo, time_bat_dau_phau_thuat, bac_si_pt,
       ma_vtth_phong_mo, dvt, so_luong_vtth
FROM fact_phau_thuat
WHERE ca_phau_thuat_id = (SELECT ca_phau_thuat_id FROM fact_phau_thuat
                          ORDER BY time_bat_dau_phau_thuat DESC LIMIT 1)
ORDER BY ma_vtth_phong_mo;


-- ══ §12. LIÊN THÔNG M04 → M02: ca mổ thuộc đợt nội trú nào ═══════════════════
--    KHÔNG có FK trực tiếp — nối bằng BỆNH NHÂN + KHOẢNG NẰM VIỆN.
--    ⚠️ Thiếu DISTINCT thì mỗi ca hiện 6 dòng giống hệt, và một ca sai trông như
--    6 ca sai. Ca LỊCH SỬ (mã `PTH…`) là ca chỉ để vẽ xu hướng, không thuộc đợt
--    nội trú nào đang mở — loại ra.
WITH ca AS (
    SELECT DISTINCT ca_phau_thuat_id, benh_nhan_ma, benh_nhan_ten, ten_dich_vu,
           time_bat_dau_phau_thuat
    FROM fact_phau_thuat)
SELECT f.ca_phau_thuat_id, f.benh_nhan_ma, f.benh_nhan_ten, f.ten_dich_vu,
       dt.luot_dieu_tri_id, dt.time_nhap_vien_dt, dt.ma_giuong_benh,
       pb.ten_phong_ban AS khoa_noi_tru,
       CASE WHEN dt.luot_dieu_tri_id IS NULL THEN 'KHONG gan duoc dot noi tru'
            ELSE 'OK' END AS kiem_tra
FROM ca f
LEFT JOIN fact_dieu_tri dt
       ON dt.ma_benh_nhan = f.benh_nhan_ma
      AND f.time_bat_dau_phau_thuat >= dt.time_nhap_vien_dt
      AND (dt.time_ra_vien IS NULL OR f.time_bat_dau_phau_thuat <= dt.time_ra_vien)
LEFT JOIN dim_phong_ban pb ON pb.ma_phong_ban = dt.ma_phong_ban
WHERE f.ca_phau_thuat_id NOT LIKE 'PTH%'
  AND date(f.time_bat_dau_phau_thuat)
      = (SELECT max(date(time_bat_dau_phau_thuat)) FROM ca)
ORDER BY f.time_bat_dau_phau_thuat;


-- ══ §13. LIÊN THÔNG M04 → M07: vật tư ca mổ ↔ danh mục kho ═══════════════════
--    `ma_vtth_phong_mo` phải NẰM TRONG `dim_thuoc_vtyt` — hai bên dùng CHUNG bộ
--    mã, đó là chỗ nối phòng mổ với kho. `ton_ngay_chot` NULL = mã lệch, hoặc kho
--    chưa chốt mặt hàng đó.
--    (Trước 28/07/2026 hai bên dùng hai bộ mã rời — VT001… vs VT0401… — nên 0/15
--    mã khớp và mục này ra NULL toàn bộ.)
WITH tieu_hao AS (
    SELECT ma_vtth_phong_mo AS ma, sum(so_luong_vtth) AS da_dung
    FROM fact_phau_thuat
    WHERE ma_vtth_phong_mo IS NOT NULL
      AND date(time_bat_dau_phau_thuat)
          = (SELECT max(date(time_bat_dau_phau_thuat)) FROM fact_phau_thuat)
    GROUP BY ma_vtth_phong_mo),
ton AS (
    SELECT ma_thuoc_vtyt, sum(sl_ton_kho) AS ton
    FROM fact_ton_kho_snapshot
    WHERE ngay_key = (SELECT max(ngay_key) FROM fact_ton_kho_snapshot)
    GROUP BY ma_thuoc_vtyt)
SELECT th.ma AS ma_vat_tu, d.ten_thuoc_vtyt, d.don_vi_tinh,
       th.da_dung AS da_dung_trong_mo,
       ton.ton    AS ton_ngay_chot,
       d.sl_ton_min,
       CASE WHEN d.ma_thuoc_vtyt IS NULL THEN 'ma KHONG co trong danh muc kho'
            WHEN ton.ton IS NULL         THEN 'kho chua chot mat hang nay'
            WHEN ton.ton <= 0            THEN 'HET KHO'
            WHEN ton.ton < d.sl_ton_min  THEN 'duoi dinh muc'
            ELSE 'OK' END AS kiem_tra
FROM tieu_hao th
LEFT JOIN dim_thuoc_vtyt d ON d.ma_thuoc_vtyt   = th.ma
LEFT JOIN ton              ON ton.ma_thuoc_vtyt = th.ma
ORDER BY th.da_dung DESC;


-- ══ §14. Xu hướng ca mổ theo ngày (14 ngày gần nhất) ═════════════════════════
--    Cuối tuần ít ca là BÌNH THƯỜNG (mổ phiên không chạy) — đường phẳng lì mọi
--    ngày mới là dấu hiệu dữ liệu bịa.
--    ⚠️ Thiếu DISTINCT là mọi cột ở đây nhân lên ~6 lần.
WITH ca AS (
    SELECT DISTINCT ca_phau_thuat_id, ma_phong_mo, time_bat_dau_phau_thuat,
           time_ket_thuc_phau_thuat, ma_tt_tai_bien, ma_tinh_trang_tv
    FROM fact_phau_thuat)
SELECT date(time_bat_dau_phau_thuat)             AS ngay,
       count(*)                                   AS so_ca,
       count_if(time_ket_thuc_phau_thuat IS NULL) AS con_dang_mo,
       count_if(ma_tt_tai_bien <> 0)              AS tai_bien,
       count_if(ma_tinh_trang_tv <> 0)            AS tu_vong,
       count(DISTINCT ma_phong_mo)                AS so_phong_su_dung
FROM ca
WHERE date(time_bat_dau_phau_thuat)
      >= (SELECT max(date(time_bat_dau_phau_thuat)) FROM ca) - INTERVAL '13' DAY
GROUP BY date(time_bat_dau_phau_thuat)
ORDER BY 1 DESC;


-- ══ §15. KIỂM TOÀN VẸN — 10 lỗi im lặng ══════════════════════════════════════
--    Tất cả PHẢI ra 0. Khác 0 = dữ liệu hỏng, và không widget nào báo cho bạn —
--    chúng chỉ hiện số sai.
--    Ba mục đầu là RIÊNG của bảng phẳng, thêm 28/07/2026.
SELECT 'PHANG: 22 cot cap ca LECH giua cac dong cung 1 ca' AS loi, count(*) AS so_dong
FROM (SELECT ca_phau_thuat_id FROM (
        SELECT DISTINCT ca_phau_thuat_id, benh_nhan_ma, ma_phong_mo, ten_dich_vu,
               time_bat_dau_phau_thuat, time_ket_thuc_phau_thuat,
               ma_tt_tai_bien, ma_tinh_trang_tv, bac_si_pt
        FROM fact_phau_thuat)
      GROUP BY ca_phau_thuat_id HAVING count(*) > 1)
UNION ALL
SELECT 'PHANG: khoa ghep (ca, ma_vtth) bi TRUNG', count(*)
FROM (SELECT ca_phau_thuat_id, ma_vtth_phong_mo FROM fact_phau_thuat
      WHERE ma_vtth_phong_mo IS NOT NULL
      GROUP BY ca_phau_thuat_id, ma_vtth_phong_mo HAVING count(*) > 1)
UNION ALL
SELECT 'PHANG: ma_vtth khong co trong danh muc kho M07', count(*)
FROM fact_phau_thuat f
LEFT JOIN dim_thuoc_vtyt d ON d.ma_thuoc_vtyt = f.ma_vtth_phong_mo
WHERE f.ma_vtth_phong_mo IS NOT NULL AND d.ma_thuoc_vtyt IS NULL
UNION ALL
SELECT 'ca mo co khoa DICH VU treo', count(*)
FROM (SELECT DISTINCT ca_phau_thuat_id, ma_dich_vu FROM fact_phau_thuat) f
LEFT JOIN dim_dich_vu d ON d.ma_dv_phau_thuat = f.ma_dich_vu
WHERE d.ma_dv_phau_thuat IS NULL
UNION ALL
SELECT 'ca mo co khoa PHONG MO treo', count(*)
FROM (SELECT DISTINCT ca_phau_thuat_id, ma_phong_mo FROM fact_phau_thuat) f
LEFT JOIN dim_phong_mo p ON p.ma_phong_mo = f.ma_phong_mo
WHERE p.ma_phong_mo IS NULL
UNION ALL
SELECT 'ca mo KET THUC truoc khi BAT DAU', count(*)
FROM (SELECT DISTINCT ca_phau_thuat_id, time_bat_dau_phau_thuat, time_ket_thuc_phau_thuat
      FROM fact_phau_thuat)
WHERE time_ket_thuc_phau_thuat IS NOT NULL
  AND time_ket_thuc_phau_thuat <= time_bat_dau_phau_thuat
UNION ALL
-- `ngay_key` suy từ mốc BẮT ĐẦU; ca vắt qua nửa đêm thì mốc kết thúc sang ngày
-- hôm sau ⇒ mọi thống kê theo ngày lệch một ngày ở đúng ca đó.
SELECT 'ca mo VAT QUA NUA DEM', count(*)
FROM (SELECT DISTINCT ca_phau_thuat_id, time_bat_dau_phau_thuat, time_ket_thuc_phau_thuat
      FROM fact_phau_thuat)
WHERE time_ket_thuc_phau_thuat IS NOT NULL
  AND date(time_ket_thuc_phau_thuat) <> date(time_bat_dau_phau_thuat)
UNION ALL
SELECT 'ngay_key LECH time_bat_dau', count(*)
FROM (SELECT DISTINCT ca_phau_thuat_id, ngay_key, time_bat_dau_phau_thuat
      FROM fact_phau_thuat)
WHERE ngay_key <> CAST(format_datetime(time_bat_dau_phau_thuat, 'yyyyMMdd') AS integer)
UNION ALL
-- Mã 0 = "Không" nên tử vong luôn phải kèm một tai biến.
SELECT 'tu vong ma tai bien = 0 (mau thuan)', count(*)
FROM (SELECT DISTINCT ca_phau_thuat_id, ma_tt_tai_bien, ma_tinh_trang_tv
      FROM fact_phau_thuat)
WHERE ma_tinh_trang_tv <> 0 AND ma_tt_tai_bien = 0
UNION ALL
SELECT 'so_luong_vtth <= 0', count(*)
FROM fact_phau_thuat
WHERE ma_vtth_phong_mo IS NOT NULL AND coalesce(so_luong_vtth, 0) <= 0;


-- ══ §16. LỆCH THÌ TÌM Ở ĐÂU ══════════════════════════════════════════════════
--
--  Triệu chứng                                   Nhìn vào
--  ─────────────────────────────────────────────────────────────────────────────
--  Số ca ra 281 thay vì 46                       QUÊN DISTINCT — bảng PHẲNG
--  Tai biến/tử vong cao gấp mấy lần API          QUÊN DISTINCT ở §6/§7/§8
--  avg thời gian mổ lệch mà trông vẫn hợp lý     QUÊN DISTINCT ở §9 (khó thấy nhất)
--  §1 vat_tu_moi_ca = 1.0                        bảng chưa được làm phẳng
--  §15 dòng đầu khác 0                           22 cột cấp ca LỆCH giữa các dòng
--                                                 cùng một ca ⇒ DISTINCT nhân dòng
--                                                 trở lại, phải đổi sang row_number
--  §2 tong_kiem < so_phong_mo                    quên coalesce NULL (bẫy 5)
--  Card trend ≠ tổng bảng /operating-rooms       card và bảng dùng 2 định nghĩa
--  Tai biến = 100% số ca                         viết IS NOT NULL thay vì <> 0
--  Join dịch vụ ra 0 dòng                        lệch tên cột (bẫy 4)
--  §13 toàn 'ma KHONG co trong danh muc kho'     M04 và M07 dùng 2 bộ mã rời
--  §12 có dòng 'KHONG gan duoc dot noi tru'      seed sinh ca mổ rời, chưa liên thông
--  Số lệch API đúng 7 tiếng                      thiếu --timezone (bẫy 1)
--  Mọi mục ra rỗng                               ngày neo sai / bảng chưa nạp (§1)
--  §15 khác 0                                    dữ liệu hỏng — sửa nguồn, đừng vá SQL
