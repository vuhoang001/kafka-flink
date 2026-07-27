-- Đối chiếu TAY từng widget M03 bằng Trino, để kiểm API có trả đúng không.
--
-- CHẠY TRÊN .60:
--     docker exec -i trino trino --server localhost:8080 \
--         --catalog hdos_silver --schema hdos_silver \
--         --timezone Asia/Ho_Chi_Minh -f /tmp/verify_m03_trino.sql
--
-- Hoặc mở phiên tương tác để tự gõ thêm:
--     docker exec -it trino trino --server localhost:8080 \
--         --catalog hdos_silver --schema hdos_silver --timezone Asia/Ho_Chi_Minh
--
-- ══════════════════════════════════════════════════════════════════════════════
-- BA THỨ PHẢI BIẾT TRƯỚC, KHÔNG THÌ SỐ SẼ LỆCH MÀ KHÔNG HIỂU VÌ SAO
-- ══════════════════════════════════════════════════════════════════════════════
--
-- 1. MÚI GIỜ. CLI mặc định UTC, còn API luôn set Asia/Ho_Chi_Minh
--    (TRINO_TIMEZONE trong app/shared/trino_client.py). Lệch 7 tiếng. Các cột
--    time_*/t_* của silver là timestamp KHÔNG kèm zone, mang giờ ĐỊA PHƯƠNG, nên
--    quanh nửa đêm `current_date` của CLI sẽ ra ngày khác API. LUÔN thêm
--    `--timezone Asia/Ho_Chi_Minh`.
--
-- 2. NGÀY BÁO CÁO không phải `current_date`. API neo theo NGÀY CHỈ ĐỊNH MỚI NHẤT
--    có trong bảng: max(date(t_chi_dinh)). Lọc bằng current_date sẽ ra rỗng mỗi
--    khi kho chưa nạp dữ liệu hôm nay.
--    ⚠️ ĐỪNG neo bằng max(date(t_tra_kq)): nuôi cấy vi sinh mất 24-72h nên kết quả
--    của nó rơi sang ngày hôm sau mọi loại khác, ngày lớn nhất theo mốc trả kết quả
--    là cái đuôi thưa chỉ còn vài ca chậm. Đã vấp đúng lỗi này rồi.
--
-- 3. HAI CHỖ LỆCH TÊN CỘT, join sai là ra 0 dòng chứ không báo lỗi:
--       fact_ket_qua_xn.ma_xn      ->  dim_xet_nghiem.ma_dv_xn     (KHÔNG phải ma_xn)
--       fact_cdha.ma_modality      ->  dim_nhom_dv_cdha.ma_nhom_dv_cdha
--    Và `dim_trang_thai_cls` dùng CHUNG cho XN lẫn CĐHA, join phải kèm `loai`.
--
-- ══════════════════════════════════════════════════════════════════════════════


-- ── 0. Ngày báo cáo — mọi truy vấn dưới đây bám vào đây ───────────────────────
--    Đối chiếu: hậu tố "ngày DD/MM" trên trend của các card.
SELECT 'ngày báo cáo XN'   AS chi_so, CAST(max(date(t_chi_dinh)) AS varchar) AS gia_tri
FROM fact_ket_qua_xn
UNION ALL
SELECT 'ngày báo cáo CĐHA', CAST(max(date(t_chi_dinh)) AS varchar) FROM fact_cdha;


-- ── 1. /lab/kpis card "Mẫu đang xử lý" ───────────────────────────────────────
--    KHÔNG lọc ngày — đây là hàng tồn tại thời điểm hiện tại, ca từ hôm qua chưa
--    trả kết quả thì vẫn đang tồn (và đó là ca chậm nhất, thứ cần nhìn nhất).
--    Đối chiếu: value = tổng, trend = "HH:.. · SH:.. · VS:.."
-- CTE rồi mới ROLLUP: Trino đòi GROUP BY ROLLUP nhận THAM CHIẾU CỘT, không nhận
-- biểu thức (`GROUP BY ROLLUP (coalesce(...))` → "must be a column reference").
WITH mau AS (
    SELECT coalesce(n.ten_nhom_xn, 'Khác') AS nhom
    FROM fact_ket_qua_xn f
    LEFT JOIN dim_xet_nghiem x ON x.ma_dv_xn  = f.ma_xn    -- lệch tên, xem lưu ý 3
    LEFT JOIN dim_nhom_xn    n ON n.ma_nhom_xn = x.ma_nhom_xn
    WHERE f.t_lay_mau IS NOT NULL AND f.t_tra_kq IS NULL
)
SELECT coalesce(nhom, '— TỔNG —') AS nhom, count(*) AS so_mau_dang_xu_ly
FROM mau
GROUP BY ROLLUP (nhom)                                     -- dòng TỔNG có nhom = NULL
ORDER BY so_mau_dang_xu_ly DESC;


-- ── 2. /lab/tat + 2 card TAT của /lab/kpis (CÙNG một query) ───────────────────
--    TAT = t_lay_mau -> t_tra_kq. Mốc bắt đầu là LẤY MẪU, không phải chỉ định:
--    thời gian bệnh nhân đi từ phòng khám xuống phòng lấy máu không phải lỗi của Lab.
--    Cột `ok`: NULL = nhóm chưa khai ngưỡng chuẩn — KHÔNG phải "đạt".
SELECT n.ten_nhom_xn                                                   AS nhom,
       CAST(round(avg(date_diff('minute', f.t_lay_mau, f.t_tra_kq))) AS integer) AS tat_thuc_te_phut,
       max(n.tat_tieu_chuan_phut)                                      AS tat_tieu_chuan_phut,
       count(*)                                                        AS so_ca,
       CASE WHEN max(n.tat_tieu_chuan_phut) IS NULL THEN NULL
            ELSE round(avg(date_diff('minute', f.t_lay_mau, f.t_tra_kq)))
                 <= max(n.tat_tieu_chuan_phut) END                     AS ok
FROM fact_ket_qua_xn f
JOIN dim_xet_nghiem x ON x.ma_dv_xn  = f.ma_xn
JOIN dim_nhom_xn    n ON n.ma_nhom_xn = x.ma_nhom_xn
WHERE f.t_tra_kq IS NOT NULL
  AND f.t_lay_mau IS NOT NULL
  AND date(f.t_tra_kq) = (SELECT max(date(t_chi_dinh)) FROM fact_ket_qua_xn)
GROUP BY n.ten_nhom_xn
ORDER BY n.ten_nhom_xn;


-- ── 3. /lab/critical-values ──────────────────────────────────────────────────
--    is_critical là BOOLEAN bên silver (spec viết `= 1` theo kiểu bit SQL Server;
--    trên Trino so boolean với số là lỗi kiểu).
SELECT bn.ma_benh_nhan, bn.ten_benh_nhan, x.ten_xn,
       coalesce(f.gia_tri_text, CAST(f.gia_tri_so AS varchar)) AS ket_qua,
       f.don_vi,
       f.ref_low, f.ref_high, f.critical_low, f.critical_high,
       nv.ten_nhan_vien AS bs_dieu_tri,
       f.t_tra_kq
FROM fact_ket_qua_xn f
JOIN      dim_benh_nhan bn ON bn.ma_benh_nhan  = f.ma_benh_nhan
LEFT JOIN dim_xet_nghiem x ON x.ma_dv_xn       = f.ma_xn
LEFT JOIN dim_nhan_vien nv ON nv.ma_nhan_vien  = f.ma_bs_dieu_tri
WHERE f.is_critical
  AND date(f.t_tra_kq) = (SELECT max(date(t_chi_dinh)) FROM fact_ket_qua_xn)
ORDER BY f.t_tra_kq DESC;


-- ── 4. /lab/sample-pipeline (phễu 5 bậc) ─────────────────────────────────────
--    chi_dinh/da_lay_mau/tra_ket_qua là TÍCH LUỸ ("đã đi được tới đây") nên giảm
--    dần. chua_thuc_hien + dang_thuc_hien là ảnh chụp HÀNG TỒN, chia đôi số mẫu
--    chưa có kết quả (chờ trước máy / đang trong máy) — cộng lại phải bằng card
--    "Mẫu đang xử lý" ở mục 1.
SELECT count_if(t_chi_dinh  IS NOT NULL)                        AS chi_dinh,
       count_if(t_lay_mau   IS NOT NULL)                        AS da_lay_mau,
       count_if(t_lay_mau   IS NOT NULL AND t_thuc_hien IS NULL) AS chua_thuc_hien,
       count_if(t_thuc_hien IS NOT NULL AND t_tra_kq IS NULL)   AS dang_thuc_hien,
       count_if(t_tra_kq    IS NOT NULL)                        AS tra_ket_qua
FROM fact_ket_qua_xn
WHERE date(t_chi_dinh) = (SELECT max(date(t_chi_dinh)) FROM fact_ket_qua_xn);


-- ── 5. /radiology/kpis card "Chỉ định CĐHA" ──────────────────────────────────
WITH ca AS (
    SELECT coalesce(m.ten_nhom_dv_cdha, 'Khác') AS nhom
    FROM fact_cdha f
    LEFT JOIN dim_nhom_dv_cdha m ON m.ma_nhom_dv_cdha = f.ma_modality   -- lệch tên
    WHERE date(f.t_chi_dinh) = (SELECT max(date(t_chi_dinh)) FROM fact_cdha)
)
SELECT coalesce(nhom, '— TỔNG —') AS nhom, count(*) AS so_ca
FROM ca
GROUP BY ROLLUP (nhom)
ORDER BY so_ca DESC;


-- ── 6. /radiology/kpis card "TAT CT thường" ──────────────────────────────────
--    Mốc là CHỈ ĐỊNH -> TRẢ KẾT QUẢ (khác TAT xét nghiệm vốn tính từ lấy mẫu):
--    ở đây thời gian bệnh nhân chờ tới lượt chụp ĐƯỢC TÍNH vào, vì hàng chờ chụp
--    chính là thứ phòng CĐHA phải điều phối.
SELECT CAST(round(avg(date_diff('minute', f.t_chi_dinh, f.t_tra_kq))) AS integer) AS tat_phut,
       count(*) AS so_ca
FROM fact_cdha f
JOIN dim_nhom_dv_cdha m ON m.ma_nhom_dv_cdha = f.ma_modality
WHERE m.ten_nhom_dv_cdha = 'CT'
  AND f.t_tra_kq IS NOT NULL AND f.t_chi_dinh IS NOT NULL
  AND date(f.t_tra_kq) = (SELECT max(date(t_chi_dinh)) FROM fact_cdha);


-- ── 7. /radiology/kpis card "Hàng chờ CT" ────────────────────────────────────
--    KHÔNG lọc ngày (realtime), cùng lý do với "Mẫu đang xử lý".
SELECT count(*) AS hang_cho_ct
FROM fact_cdha f
JOIN dim_nhom_dv_cdha m ON m.ma_nhom_dv_cdha = f.ma_modality
WHERE m.ten_nhom_dv_cdha = 'CT'
  AND f.t_chi_dinh IS NOT NULL AND f.t_thuc_hien IS NULL;


-- ── 8. /radiology/kpis card "PACS Storage" ───────────────────────────────────
--    Sắp theo CẢ (date_key, time_key): một ngày có nhiều mốc giờ, sắp mỗi date_key
--    thì Trino trả mốc giờ tuỳ ý trong ngày đó.
SELECT date_key, time_key, dung_luong_da_dung_gb, tong_dung_luong_gb, ty_le_su_dung
FROM fact_pacs_storage
ORDER BY date_key DESC, time_key DESC
LIMIT 1;


-- ── 9. /radiology/orders ─────────────────────────────────────────────────────
--    `ts.ten_trang_thai IS NULL OR <> 'Trả kết quả'` — KHÔNG viết gọn thành `<>`:
--    trong SQL, NULL <> 'x' ra NULL (không phải TRUE), nên ca có mã trạng thái lạ
--    sẽ BIẾN MẤT lặng lẽ khỏi bảng "đang xử lý" — đúng ca bất thường nhất cần nhìn.
SELECT bn.ten_benh_nhan, m.ten_nhom_dv_cdha, dv.ten_dv_cdha,
       ts.ten_trang_thai, nv.ten_nhan_vien AS bs_doc,
       f.accession_number, f.t_chi_dinh
FROM fact_cdha f
JOIN      dim_benh_nhan     bn ON bn.ma_benh_nhan     = f.ma_benh_nhan
LEFT JOIN dim_nhom_dv_cdha  m  ON m.ma_nhom_dv_cdha   = f.ma_modality
LEFT JOIN dim_dich_vu_cdha  dv ON dv.ma_dv_cdha       = f.ma_dv_cdha
LEFT JOIN dim_trang_thai_cls ts ON ts.ma_trang_thai   = f.ma_trang_thai
                               AND ts.loai            = 'CĐHA'      -- BẮT BUỘC
LEFT JOIN dim_nhan_vien     nv ON nv.ma_nhan_vien     = f.ma_bs_doc
WHERE (ts.ten_trang_thai IS NULL OR ts.ten_trang_thai <> 'Trả kết quả')
  AND date(f.t_chi_dinh) = (SELECT max(date(t_chi_dinh)) FROM fact_cdha)
ORDER BY f.t_chi_dinh DESC
LIMIT 20;


-- ── 10. TRUY NGUỒN: dòng nào là dữ liệu thật, dòng nào là seed ───────────────
--     Mọi lô ingest đều gắn _source. Đây là cách phân biệt duy nhất.
SELECT '_fact_ket_qua_xn' AS bang, _source, count(*) AS so_dong FROM fact_ket_qua_xn GROUP BY _source
UNION ALL SELECT 'fact_cdha',        _source, count(*) FROM fact_cdha        GROUP BY _source
UNION ALL SELECT 'fact_phau_thuat',  _source, count(*) FROM fact_phau_thuat  GROUP BY _source
UNION ALL SELECT 'fact_kham_chua_benh', _source, count(*) FROM fact_kham_chua_benh GROUP BY _source
ORDER BY 1, 3 DESC;
