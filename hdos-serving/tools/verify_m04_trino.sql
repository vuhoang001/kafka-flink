-- Đối chiếu TAY từng widget M04 (phẫu thuật & gây mê) bằng Trino.
--
-- CHẠY TRÊN .60:
--     docker exec -i trino trino --server localhost:8080 \
--         --catalog hdos_silver --schema hdos_silver \
--         --timezone Asia/Ho_Chi_Minh -f /tmp/verify_m04_trino.sql
--
-- ══════════════════════════════════════════════════════════════════════════════
-- BỐN THỨ PHẢI BIẾT TRƯỚC
-- ══════════════════════════════════════════════════════════════════════════════
--
-- 1. MÚI GIỜ — y như M03: cột time_* là timestamp KHÔNG kèm zone, mang giờ ĐỊA
--    PHƯƠNG, còn CLI mặc định UTC. Thiếu `--timezone Asia/Ho_Chi_Minh` là quanh
--    nửa đêm số ra khác API 7 tiếng.
--
-- 2. NGÀY BÁO CÁO neo theo `max(date(time_bat_dau_phau_thuat))`, KHÔNG phải
--    `current_date`: kho chưa nạp dữ liệu hôm nay thì lọc current_date ra rỗng.
--
-- 3. TAI BIẾN / TỬ VONG dùng mã `0 = "Không"` ⇒ MỌI ca đều có giá trị. Đếm
--    `<> 0`, KHÔNG phải `IS NOT NULL` — viết IS NOT NULL là ra 100% ca tai biến.
--
-- 4. LỆCH TÊN CỘT khi join dịch vụ, sai là ra 0 dòng chứ không báo lỗi:
--       fact_phau_thuat.ma_dich_vu  ->  dim_dich_vu.ma_dv_phau_thuat
--    Và `fact_vat_tu_phau_thuat` KHÔNG có cột ngày: muốn lọc theo ngày thì phải
--    join `ca_phau_thuat_id` sang `fact_phau_thuat` (cố ý, xem seed/README.md).
--
-- ══════════════════════════════════════════════════════════════════════════════


-- ── 0. Ngày báo cáo — mọi truy vấn dưới đây bám vào đây ───────────────────────
SELECT 'ngày báo cáo mổ' AS chi_so,
       CAST(max(date(time_bat_dau_phau_thuat)) AS varchar) AS gia_tri
FROM fact_phau_thuat;


-- ── 1. Card "Số phòng mổ" ─────────────────────────────────────────────────────
--    Tổng phòng đếm trên DIM (master data, không phụ thuộc hôm nay có mổ hay
--    không). Trạng thái thì phải lấy từ FACT — dim_phong_mo chỉ có mã + tên.
SELECT count(*) AS so_phong_mo FROM dim_phong_mo;


-- ── 2. Trạng thái từng phòng mổ (widget "Trạng thái phòng mổ") ────────────────
--    Quy tắc, theo đúng thứ tự ưu tiên:
--      · phòng có ca CHƯA ĐÓNG (time_ket_thuc NULL) -> Đang mổ, bất kể mã trạng
--        thái ghi trong ca là gì (mã là ảnh chụp lúc ghi, ca chưa đóng là sự thật);
--      · còn lại lấy trạng thái của ca GẦN NHẤT trong ngày (Vệ sinh / Sẵn sàng —
--        đây là trạng thái phòng SAU ca đó, thứ điều phối viên cần biết);
--      · phòng không có ca nào hôm nay -> Sẵn sàng (mã 2).
--    Ba cột dịch vụ / bác sĩ / thời gian còn lại CHỈ lấy từ ca ĐANG MỔ, để trống
--    với phòng không mổ: cột spec đặt tên là "đang thực hiện", điền ca vừa xong
--    vào đó thì màn hình báo phòng đang mổ trong khi nó đang lau dọn.
--    Thời gian còn lại = mốc chuẩn của dịch vụ trừ số phút đã mổ. Âm = ca đã quá
--    giờ chuẩn, KHÔNG phải lỗi dữ liệu.
WITH ngay AS (SELECT max(date(time_bat_dau_phau_thuat)) AS d FROM fact_phau_thuat),
ca_hom_nay AS (
    SELECT f.* FROM fact_phau_thuat f, ngay
    WHERE date(f.time_bat_dau_phau_thuat) = ngay.d
),
-- Ca đang mổ của từng phòng. row_number vì về lý thuyết một phòng có thể sót ca
-- cũ chưa đóng (quên bấm kết thúc) — lấy ca mới nhất, đừng nhân đôi dòng phòng.
dang_mo AS (
    SELECT * FROM (
        SELECT c.*, row_number() OVER (PARTITION BY c.ma_phong_mo
                                       ORDER BY c.time_bat_dau_phau_thuat DESC) AS rn
        FROM ca_hom_nay c WHERE c.time_ket_thuc_phau_thuat IS NULL
    ) WHERE rn = 1
),
gan_nhat AS (
    SELECT * FROM (
        SELECT c.*, row_number() OVER (PARTITION BY c.ma_phong_mo
                                       ORDER BY c.time_bat_dau_phau_thuat DESC) AS rn
        FROM ca_hom_nay c
    ) WHERE rn = 1
)
SELECT p.ma_phong_mo,
       p.ten_phong_mo,
       coalesce(tt.ten_trang_thai_phong_mo, 'Sẵn sàng') AS trang_thai,
       dm.ten_dich_vu                                   AS dich_vu_dang_thuc_hien,
       nv.ten_nhan_vien                                 AS bac_si_chinh,
       dm.time_bat_dau_phau_thuat                       AS bat_dau_ca_dang_mo,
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


-- ── 3. Card "Ca mổ hôm nay" — đã thực hiện / tổng ─────────────────────────────
--    ⚠️ "Tổng ca THEO LỊCH" của spec chưa có nguồn: HIS không đẩy ca đã lên lịch
--    mà chưa mổ, fact chỉ có ca ĐÃ VÀO PHÒNG. Nên mẫu số ở đây là tổng ca đã bắt
--    đầu trong ngày, và tỷ lệ này KHÔNG phải "tiến độ so với lịch mổ".
SELECT count_if(time_ket_thuc_phau_thuat IS NOT NULL) AS da_thuc_hien,
       count_if(time_ket_thuc_phau_thuat IS NULL)     AS dang_mo,
       count(*)                                       AS tong_ca
FROM fact_phau_thuat
WHERE date(time_bat_dau_phau_thuat)
      = (SELECT max(date(time_bat_dau_phau_thuat)) FROM fact_phau_thuat);


-- ── 4. Danh sách ca mổ hôm nay (click vào card ở mục 3) ───────────────────────
--    Ekip = 3 vai trò spec yêu cầu hiển thị: BS chính · BS gây mê · Điều dưỡng.
SELECT f.time_bat_dau_phau_thuat AS ngay_thuc_hien,
       f.benh_nhan_ma            AS ma_benh_nhan,
       f.benh_nhan_ten           AS benh_nhan,
       f.ten_dich_vu             AS dich_vu_thuc_hien,
       bs.ten_nhan_vien          AS bac_si_chinh,
       gm.ten_nhan_vien          AS bac_si_gay_me,
       dd.ten_nhan_vien          AS dieu_duong,
       pm.ten_phong_mo
FROM fact_phau_thuat f
LEFT JOIN dim_nhan_vien bs ON bs.ma_nhan_vien = f.bac_si_pt
LEFT JOIN dim_nhan_vien gm ON gm.ma_nhan_vien = f.bac_si_gay_me
LEFT JOIN dim_nhan_vien dd ON dd.ma_nhan_vien = f.dieu_duong
LEFT JOIN dim_phong_mo  pm ON pm.ma_phong_mo  = f.ma_phong_mo
WHERE date(f.time_bat_dau_phau_thuat)
      = (SELECT max(date(time_bat_dau_phau_thuat)) FROM fact_phau_thuat)
ORDER BY f.time_bat_dau_phau_thuat;


-- ── 5. Card "Tai biến" + danh sách ────────────────────────────────────────────
--    `<> 0`, xem lưu ý 3 ở đầu file. Mô tả lấy từ dim để hiện đúng loại tai biến.
SELECT tb.mo_ta_tt_tai_bien   AS loai_tai_bien,
       f.benh_nhan_ma, f.benh_nhan_ten, f.ten_dich_vu,
       bs.ten_nhan_vien       AS bac_si_chinh,
       gm.ten_nhan_vien       AS bac_si_gay_me,
       dd.ten_nhan_vien       AS dieu_duong,
       f.time_bat_dau_phau_thuat
FROM fact_phau_thuat f
JOIN      dim_tai_bien  tb ON tb.ma_tt_tai_bien = f.ma_tt_tai_bien
LEFT JOIN dim_nhan_vien bs ON bs.ma_nhan_vien   = f.bac_si_pt
LEFT JOIN dim_nhan_vien gm ON gm.ma_nhan_vien   = f.bac_si_gay_me
LEFT JOIN dim_nhan_vien dd ON dd.ma_nhan_vien   = f.dieu_duong
WHERE f.ma_tt_tai_bien <> 0
  AND date(f.time_bat_dau_phau_thuat)
      = (SELECT max(date(time_bat_dau_phau_thuat)) FROM fact_phau_thuat)
ORDER BY f.time_bat_dau_phau_thuat;


-- ── 6. Card "Tử vong" + danh sách ─────────────────────────────────────────────
--    Cùng quy ước mã 0. Ngày neo thường 0 ca — tỷ lệ tử vong sau mổ ~0,3% nên
--    KHÔNG lọc ngày khi muốn xem toàn kỳ (bỏ điều kiện date ở dưới).
SELECT tv.mo_ta_tinh_trang_tv AS tinh_trang,
       f.benh_nhan_ma, f.benh_nhan_ten, f.ten_dich_vu,
       bs.ten_nhan_vien       AS bac_si_chinh,
       f.time_bat_dau_phau_thuat
FROM fact_phau_thuat f
JOIN      dim_tu_vong   tv ON tv.ma_tinh_trang_tv = f.ma_tinh_trang_tv
LEFT JOIN dim_nhan_vien bs ON bs.ma_nhan_vien     = f.bac_si_pt
WHERE f.ma_tinh_trang_tv <> 0
  AND date(f.time_bat_dau_phau_thuat)
      = (SELECT max(date(time_bat_dau_phau_thuat)) FROM fact_phau_thuat)
ORDER BY f.time_bat_dau_phau_thuat;


-- ── 7. Vật tư phòng mổ — kiểm kê tự động (theo ngày) ──────────────────────────
--    Bảng vật tư KHÔNG có cột ngày: ngày đến từ ca mổ, nên bắt buộc join.
--    `so_ca` để cạnh `so_luong` là có lý do: 441 miếng gạc chỉ đọc được khi biết
--    nó rải trên bao nhiêu ca.
SELECT v.ten_vat_tu,
       dv.dvt_ten                       AS don_vi,
       sum(v.so_luong)                  AS so_luong,
       count(DISTINCT v.ca_phau_thuat_id) AS so_ca
FROM fact_vat_tu_phau_thuat v
JOIN      fact_phau_thuat f  ON f.ca_phau_thuat_id = v.ca_phau_thuat_id
LEFT JOIN dim_vat_tu      vt ON vt.ma_vat_tu       = v.ma_vat_tu
LEFT JOIN dim_dvt         dv ON dv.dvt_ma          = v.dvt_ma
WHERE date(f.time_bat_dau_phau_thuat)
      = (SELECT max(date(time_bat_dau_phau_thuat)) FROM fact_phau_thuat)
GROUP BY v.ten_vat_tu, dv.dvt_ten
ORDER BY so_luong DESC;


-- ── 8. Vật tư của MỘT ca mổ (drill-down từ danh sách ca) ──────────────────────
--    Đổi mã ca cho phù hợp — mã có nhúng ngày và ngày ĐÃ ĐƯỢC TỊNH TIẾN lúc seed,
--    nên đừng chép nguyên mã trong file CSV vào đây.
SELECT v.ten_vat_tu, v.so_luong, dv.dvt_ten AS don_vi, vt.nhom_vat_tu
FROM fact_vat_tu_phau_thuat v
LEFT JOIN dim_vat_tu vt ON vt.ma_vat_tu = v.ma_vat_tu
LEFT JOIN dim_dvt    dv ON dv.dvt_ma    = v.dvt_ma
WHERE v.ca_phau_thuat_id = (
        SELECT ca_phau_thuat_id FROM fact_phau_thuat
        ORDER BY time_bat_dau_phau_thuat DESC LIMIT 1)
ORDER BY vt.nhom_vat_tu, v.ten_vat_tu;
