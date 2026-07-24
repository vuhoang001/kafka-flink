-- ============================================================================
-- HDOS · Datamart Khám chữa bệnh (M01) — seed 50 bản ghi/ngày
-- Sinh bởi tools/seed_kcb_50.py · ngày: 2026-07-24
--
-- Khoá trạng thái trong kho là INT (KT01→1, XN03→3, TT02→2) vì silver khai
-- các cột *_id kiểu integer; mã chữ chỉ là nhãn, xem cột *_code dưới đây.
-- ============================================================================

-- ─────────────────────────── SEED DIMENSION ───────────────────────────

INSERT INTO iceberg.hdos_silver.dim_phong_ban
    (ma_phong_ban, ten_phong_ban)
VALUES
    ('PB001', 'Cấp cứu'),
    ('PB002', 'Sản khoa'),
    ('PB003', 'Nhi khoa'),
    ('PB004', 'Ung bướu'),
    ('PB005', 'Tim mạch'),
    ('PB006', 'Khám bệnh'),
    ('PB007', 'Nội tổng hợp');

INSERT INTO iceberg.hdos_silver.dim_benh_nhan
    (ma_benh_nhan, ten_benh_nhan)
VALUES
    ('BN001', 'Nguyễn Thị Hồng Đào'),
    ('BN002', 'Trần Văn Lâm'),
    ('BN003', 'Lê Thị Mỹ Duyên'),
    ('BN004', 'Phạm Quốc Hưng'),
    ('BN005', 'Hoàng Thị Ngọc Bích'),
    ('BN006', 'Vũ Đình Chiến'),
    ('BN007', 'Đặng Thị Thu Hiền'),
    ('BN008', 'Bùi Văn Thắng'),
    ('BN009', 'Đỗ Thị Kiều Trang'),
    ('BN010', 'Hồ Minh Nhật'),
    ('BN011', 'Ngô Thị Phương Thảo'),
    ('BN012', 'Dương Văn Tiến'),
    ('BN013', 'Lý Thị Cẩm Tú'),
    ('BN014', 'Trịnh Hoàng Long'),
    ('BN015', 'Cao Thị Bảo Ngọc'),
    ('BN016', 'Mai Văn Cường'),
    ('BN017', 'Đinh Thị Hải Yến'),
    ('BN018', 'Phan Trọng Nghĩa'),
    ('BN019', 'Võ Thị Kim Chi'),
    ('BN020', 'Huỳnh Văn Lợi'),
    ('BN021', 'Tạ Thị Ánh Tuyết'),
    ('BN022', 'Lương Đức Anh'),
    ('BN023', 'Chu Thị Hạnh Dung'),
    ('BN024', 'Tô Văn Sáng'),
    ('BN025', 'Đoàn Thị Mộng Thu'),
    ('BN026', 'Hà Quang Vinh'),
    ('BN027', 'Lâm Thị Ngọc Hân'),
    ('BN028', 'Nguyễn Bá Lộc'),
    ('BN029', 'Trần Thị Tuyết Mai'),
    ('BN030', 'Lê Văn Hoà'),
    ('BN031', 'Phạm Thị Bích Ngân'),
    ('BN032', 'Hoàng Văn Dũng'),
    ('BN033', 'Vũ Thị Lệ Quyên'),
    ('BN034', 'Đặng Minh Khôi'),
    ('BN035', 'Bùi Thị Xuân Đài'),
    ('BN036', 'Đỗ Văn Toàn'),
    ('BN037', 'Hồ Thị Diễm My'),
    ('BN038', 'Ngô Văn Phúc'),
    ('BN039', 'Dương Thị Thuý Kiều'),
    ('BN040', 'Lý Văn Đông'),
    ('BN041', 'Trịnh Thị Kim Yến'),
    ('BN042', 'Cao Văn Hải'),
    ('BN043', 'Mai Thị Hoài Thương'),
    ('BN044', 'Đinh Văn Nam'),
    ('BN045', 'Phan Thị Tú Trinh'),
    ('BN046', 'Võ Thanh Tùng'),
    ('BN047', 'Huỳnh Thị Mai Linh'),
    ('BN048', 'Tạ Văn Bình'),
    ('BN049', 'Lương Thị Kim Phụng'),
    ('BN050', 'Chu Văn Khang');

INSERT INTO iceberg.hdos_silver.dim_nhan_vien
    (ma_nhan_vien, ten_nhan_vien, vai_tro)
VALUES
    ('NV001', 'Nguyễn Văn Khoa', 'Bác sĩ'),
    ('NV002', 'Trần Thị Bích Hạnh', 'Bác sĩ'),
    ('NV003', 'Lê Quang Đạo', 'Bác sĩ'),
    ('NV004', 'Phạm Thị Minh Nguyệt', 'Bác sĩ'),
    ('NV005', 'Hoàng Đức Trung', 'Bác sĩ'),
    ('NV006', 'Vũ Thị Kim Oanh', 'Bác sĩ'),
    ('NV007', 'Đặng Hữu Phước', 'Bác sĩ'),
    ('NV008', 'Bùi Thị Thanh Vân', 'Bác sĩ'),
    ('NV009', 'Đỗ Ngọc Sơn', 'Bác sĩ'),
    ('NV010', 'Hồ Thị Lan Anh', 'Bác sĩ'),
    ('NV011', 'Ngô Bá Tùng', 'Bác sĩ'),
    ('NV012', 'Dương Thị Hồng Nhung', 'Bác sĩ'),
    ('NV013', 'Lý Gia Bảo', 'Bác sĩ'),
    ('NV014', 'Trịnh Thị Diệu Linh', 'Bác sĩ'),
    ('NV015', 'Cao Minh Quân', 'Bác sĩ');

INSERT INTO iceberg.hdos_silver.dim_trang_thai_kham
    (trang_thai_kham_id, ma_trang_thai_kham, trang_thai_kham_desc)
VALUES
    (1, 'KT01', 'Đang chờ'),
    (2, 'KT02', 'Đang khám'),
    (3, 'KT03', 'Đã khám xong');

INSERT INTO iceberg.hdos_silver.dim_trang_thai_xn
    (trang_thai_xn_id, ma_trang_thai_xn, trang_thai_xn_desc)
VALUES
    (1, 'XN01', 'Chờ xét nghiệm'),
    (2, 'XN02', 'Đã lấy mẫu'),
    (3, 'XN03', 'Đang xét nghiệm'),
    (4, 'XN04', 'Đã trả kết quả'),
    (5, 'XN05', 'Đã duyệt KQ'),
    (6, 'XN06', 'Đã đăng ký khám (Không có XN)');

INSERT INTO iceberg.hdos_silver.dim_tt_thanh_toan
    (ma_tt_thanh_toan, ma_tt_thanh_toan_code, ma_thanh_toan_decs)
VALUES
    (1, 'TT01', 'Chưa tạm ứng'),
    (2, 'TT02', 'Đã tạm ứng'),
    (3, 'TT03', 'Đã thanh toán');


-- ───────────────────────────── SEED FACT ──────────────────────────────

-- 50 lượt khám ngày 24/07/2026
INSERT INTO iceberg.hdos_silver.fact_kham_chua_benh
    (so_kham_benh_id, benh_nhan_ma, benh_nhan_ten, ma_nhan_vien, ma_phong_ban, trang_thai_kham_id, trang_thai_xn_id, ma_tt_thanh_toan, trang_thai_ylenh_thuoc, is_ca_cap_cuu, is_phan_cong_KCB, trang_thai_nhap_vien, time_dang_ky_kham, time_bat_dau_kham, time_chi_dinh_cls, time_lay_mau, time_chay_may_xn, time_tra_ket_qua_xn, time_ra_ylenh, time_thanh_toan, time_xuat_thuoc, time_hoan_thanh)
VALUES
    ('SK20260724-001', 'BN022', 'Lương Đức Anh', NULL, 'PB001', 1, 6, 1, 'Chưa có y lệnh', true, false, false, '2026-07-24T07:34:51', NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL),
    ('SK20260724-002', 'BN019', 'Võ Thị Kim Chi', NULL, 'PB001', 1, 6, 1, 'Chưa có y lệnh', true, false, false, '2026-07-24T07:35:51', NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL),
    ('SK20260724-003', 'BN021', 'Tạ Thị Ánh Tuyết', 'NV003', 'PB005', 1, 6, 1, 'Chưa có y lệnh', false, true, false, '2026-07-24T07:36:51', NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL),
    ('SK20260724-004', 'BN031', 'Phạm Thị Bích Ngân', 'NV004', 'PB004', 1, 6, 1, 'Chưa có y lệnh', false, true, false, '2026-07-24T07:37:51', NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL),
    ('SK20260724-005', 'BN047', 'Huỳnh Thị Mai Linh', 'NV005', 'PB004', 1, 6, 1, 'Chưa có y lệnh', false, true, false, '2026-07-24T07:38:51', NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL),
    ('SK20260724-006', 'BN020', 'Huỳnh Văn Lợi', 'NV006', 'PB003', 1, 6, 1, 'Chưa có y lệnh', false, true, false, '2026-07-24T07:39:51', NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL),
    ('SK20260724-007', 'BN023', 'Chu Thị Hạnh Dung', 'NV007', 'PB005', 1, 6, 1, 'Chưa có y lệnh', false, true, false, '2026-07-24T07:40:51', NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL),
    ('SK20260724-008', 'BN034', 'Đặng Minh Khôi', 'NV008', 'PB006', 1, 6, 1, 'Chưa có y lệnh', false, true, false, '2026-07-24T07:42:51', NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL),
    ('SK20260724-009', 'BN038', 'Ngô Văn Phúc', 'NV009', 'PB005', 1, 6, 1, 'Chưa có y lệnh', false, true, false, '2026-07-24T07:43:51', NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL),
    ('SK20260724-010', 'BN004', 'Phạm Quốc Hưng', 'NV010', 'PB005', 1, 6, 1, 'Chưa có y lệnh', false, true, false, '2026-07-24T07:45:51', NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL),
    ('SK20260724-011', 'BN028', 'Nguyễn Bá Lộc', 'NV011', 'PB006', 1, 6, 1, 'Chưa có y lệnh', false, true, false, '2026-07-24T07:47:51', NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL),
    ('SK20260724-012', 'BN009', 'Đỗ Thị Kiều Trang', 'NV012', 'PB007', 1, 6, 1, 'Chưa có y lệnh', false, true, false, '2026-07-24T07:48:51', NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL),
    ('SK20260724-013', 'BN039', 'Dương Thị Thuý Kiều', 'NV013', 'PB005', 1, 6, 1, 'Chưa có y lệnh', false, true, false, '2026-07-24T07:50:51', NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL),
    ('SK20260724-014', 'BN033', 'Vũ Thị Lệ Quyên', 'NV014', 'PB002', 1, 6, 1, 'Chưa có y lệnh', false, true, false, '2026-07-24T07:51:51', NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL),
    ('SK20260724-015', 'BN045', 'Phan Thị Tú Trinh', 'NV015', 'PB005', 1, 6, 1, 'Chưa có y lệnh', false, true, false, '2026-07-24T07:52:51', NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL),
    ('SK20260724-016', 'BN014', 'Trịnh Hoàng Long', 'NV001', 'PB005', 1, 6, 1, 'Chưa có y lệnh', false, true, false, '2026-07-24T07:51:51', NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL),
    ('SK20260724-017', 'BN016', 'Mai Văn Cường', 'NV002', 'PB004', 2, 1, 2, 'Chưa có y lệnh', false, true, false, '2026-07-24T07:12:51', '2026-07-24T08:23:51', '2026-07-24T08:35:51', NULL, NULL, NULL, NULL, NULL, NULL, NULL),
    ('SK20260724-018', 'BN049', 'Lương Thị Kim Phụng', 'NV003', 'PB003', 2, 1, 2, 'Chưa có y lệnh', false, true, false, '2026-07-24T07:15:51', '2026-07-24T08:23:51', '2026-07-24T08:28:51', NULL, NULL, NULL, NULL, NULL, NULL, NULL),
    ('SK20260724-019', 'BN026', 'Hà Quang Vinh', 'NV004', 'PB006', 2, 1, 2, 'Chưa có y lệnh', false, true, false, '2026-07-24T07:05:51', '2026-07-24T08:11:51', '2026-07-24T08:22:51', NULL, NULL, NULL, NULL, NULL, NULL, NULL),
    ('SK20260724-020', 'BN044', 'Đinh Văn Nam', 'NV005', 'PB003', 2, 1, 2, 'Chưa có y lệnh', false, true, false, '2026-07-24T06:59:51', '2026-07-24T08:03:51', '2026-07-24T08:15:51', NULL, NULL, NULL, NULL, NULL, NULL, NULL),
    ('SK20260724-021', 'BN001', 'Nguyễn Thị Hồng Đào', 'NV006', 'PB004', 2, 2, 2, 'Chưa có y lệnh', false, true, false, '2026-07-24T06:50:51', '2026-07-24T07:52:51', '2026-07-24T08:03:51', '2026-07-24T08:09:51', NULL, NULL, NULL, NULL, NULL, NULL),
    ('SK20260724-022', 'BN032', 'Hoàng Văn Dũng', 'NV007', 'PB003', 2, 2, 2, 'Chưa có y lệnh', false, true, false, '2026-07-24T06:40:51', '2026-07-24T07:40:51', '2026-07-24T07:52:51', '2026-07-24T08:02:51', NULL, NULL, NULL, NULL, NULL, NULL),
    ('SK20260724-023', 'BN046', 'Võ Thanh Tùng', 'NV008', 'PB003', 2, 2, 2, 'Chưa có y lệnh', false, true, false, '2026-07-24T06:39:51', '2026-07-24T07:37:51', '2026-07-24T07:48:51', '2026-07-24T07:56:51', NULL, NULL, NULL, NULL, NULL, NULL),
    ('SK20260724-024', 'BN011', 'Ngô Thị Phương Thảo', 'NV009', 'PB003', 2, 2, 2, 'Chưa có y lệnh', false, true, false, '2026-07-24T06:43:51', '2026-07-24T07:39:51', '2026-07-24T07:44:51', '2026-07-24T07:49:51', NULL, NULL, NULL, NULL, NULL, NULL),
    ('SK20260724-025', 'BN036', 'Đỗ Văn Toàn', 'NV010', 'PB006', 2, 3, 2, 'Chưa có y lệnh', false, true, false, '2026-07-24T06:20:51', '2026-07-24T07:14:51', '2026-07-24T07:25:51', '2026-07-24T07:35:51', '2026-07-24T07:43:51', NULL, NULL, NULL, NULL, NULL),
    ('SK20260724-026', 'BN030', 'Lê Văn Hoà', 'NV011', 'PB003', 2, 3, 2, 'Chưa có y lệnh', false, true, false, '2026-07-24T06:14:51', '2026-07-24T07:06:51', '2026-07-24T07:14:51', '2026-07-24T07:21:51', '2026-07-24T07:36:51', NULL, NULL, NULL, NULL, NULL),
    ('SK20260724-027', 'BN018', 'Phan Trọng Nghĩa', 'NV012', 'PB007', 2, 3, 2, 'Chưa có y lệnh', false, true, false, '2026-07-24T06:16:51', '2026-07-24T07:06:51', '2026-07-24T07:12:51', '2026-07-24T07:16:51', '2026-07-24T07:30:51', NULL, NULL, NULL, NULL, NULL),
    ('SK20260724-028', 'BN029', 'Trần Thị Tuyết Mai', 'NV013', 'PB006', 2, 3, 2, 'Chưa có y lệnh', false, true, false, '2026-07-24T06:07:51', '2026-07-24T06:55:51', '2026-07-24T07:04:51', '2026-07-24T07:14:51', '2026-07-24T07:23:51', NULL, NULL, NULL, NULL, NULL),
    ('SK20260724-029', 'BN042', 'Cao Văn Hải', 'NV014', 'PB002', 2, 6, 2, 'Chưa có y lệnh', false, true, false, '2026-07-24T06:31:51', '2026-07-24T07:17:51', NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL),
    ('SK20260724-030', 'BN003', 'Lê Thị Mỹ Duyên', 'NV015', 'PB004', 2, 6, 2, 'Chưa có y lệnh', false, true, false, '2026-07-24T06:26:51', '2026-07-24T07:10:51', NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL),
    ('SK20260724-031', 'BN035', 'Bùi Thị Xuân Đài', 'NV001', 'PB003', 3, 4, 3, 'Đã ra y lệnh', false, true, false, '2026-07-24T06:06:51', '2026-07-24T06:48:51', '2026-07-24T06:58:51', '2026-07-24T07:08:51', '2026-07-24T07:21:51', '2026-07-24T07:58:51', '2026-07-24T08:10:51', '2026-07-24T08:22:51', '2026-07-24T08:32:51', '2026-07-24T08:37:51'),
    ('SK20260724-032', 'BN008', 'Bùi Văn Thắng', 'NV002', 'PB007', 3, 4, 3, 'Đã ra y lệnh', false, true, false, '2026-07-24T06:14:51', '2026-07-24T06:54:51', '2026-07-24T07:01:51', '2026-07-24T07:11:51', '2026-07-24T07:23:51', '2026-07-24T08:00:51', '2026-07-24T08:08:51', '2026-07-24T08:18:51', '2026-07-24T08:25:51', '2026-07-24T08:32:51'),
    ('SK20260724-033', 'BN048', 'Tạ Văn Bình', 'NV003', 'PB002', 3, 4, 3, 'Đã ra y lệnh', false, true, true, '2026-07-24T06:25:51', '2026-07-24T07:03:51', '2026-07-24T07:10:51', '2026-07-24T07:20:51', '2026-07-24T07:26:51', '2026-07-24T07:50:51', '2026-07-24T08:02:51', '2026-07-24T08:09:51', '2026-07-24T08:21:51', '2026-07-24T08:27:51'),
    ('SK20260724-034', 'BN043', 'Mai Thị Hoài Thương', 'NV004', 'PB007', 3, 4, 3, 'Đã ra y lệnh', false, true, false, '2026-07-24T06:26:51', '2026-07-24T07:02:51', '2026-07-24T07:13:51', '2026-07-24T07:22:51', '2026-07-24T07:27:51', '2026-07-24T07:52:51', '2026-07-24T07:58:51', '2026-07-24T08:07:51', '2026-07-24T08:17:51', '2026-07-24T08:22:51'),
    ('SK20260724-035', 'BN027', 'Lâm Thị Ngọc Hân', 'NV005', 'PB007', 3, 4, 3, 'Đã ra y lệnh', false, true, false, '2026-07-24T06:33:51', '2026-07-24T07:07:51', '2026-07-24T07:13:51', '2026-07-24T07:19:51', '2026-07-24T07:24:51', '2026-07-24T07:46:51', '2026-07-24T07:59:51', '2026-07-24T08:07:51', '2026-07-24T08:11:51', '2026-07-24T08:17:51'),
    ('SK20260724-036', 'BN007', 'Đặng Thị Thu Hiền', 'NV006', 'PB005', 3, 4, 3, 'Đã ra y lệnh', false, true, false, '2026-07-24T06:02:51', '2026-07-24T06:35:51', '2026-07-24T06:47:51', '2026-07-24T06:54:51', '2026-07-24T07:09:51', '2026-07-24T07:48:51', '2026-07-24T07:54:51', '2026-07-24T07:57:51', '2026-07-24T08:09:51', '2026-07-24T08:12:51'),
    ('SK20260724-037', 'BN005', 'Hoàng Thị Ngọc Bích', 'NV007', 'PB004', 3, 4, 3, 'Đã ra y lệnh', false, true, false, '2026-07-24T06:10:51', '2026-07-24T06:41:51', '2026-07-24T06:47:51', '2026-07-24T06:55:51', '2026-07-24T07:03:51', '2026-07-24T07:38:51', '2026-07-24T07:53:51', '2026-07-24T07:56:51', '2026-07-24T08:02:51', '2026-07-24T08:08:51'),
    ('SK20260724-038', 'BN040', 'Lý Văn Đông', 'NV008', 'PB001', 3, 5, 3, 'Đã xuất thuốc', true, true, true, '2026-07-24T05:53:51', '2026-07-24T06:23:51', '2026-07-24T06:32:51', '2026-07-24T06:38:51', '2026-07-24T06:52:51', '2026-07-24T07:37:51', '2026-07-24T07:42:51', '2026-07-24T07:52:51', '2026-07-24T08:00:51', '2026-07-24T08:03:51'),
    ('SK20260724-039', 'BN024', 'Tô Văn Sáng', 'NV009', 'PB007', 3, 5, 3, 'Đã xuất thuốc', false, true, false, '2026-07-24T06:01:51', '2026-07-24T06:30:51', '2026-07-24T06:36:51', '2026-07-24T06:46:51', '2026-07-24T07:01:51', '2026-07-24T07:31:51', '2026-07-24T07:44:51', '2026-07-24T07:50:51', '2026-07-24T07:56:51', '2026-07-24T07:58:51'),
    ('SK20260724-040', 'BN050', 'Chu Văn Khang', 'NV010', 'PB007', 3, 5, 3, 'Đã xuất thuốc', false, true, true, '2026-07-24T06:20:51', '2026-07-24T06:47:51', '2026-07-24T06:52:51', '2026-07-24T07:01:51', '2026-07-24T07:10:51', '2026-07-24T07:35:51', '2026-07-24T07:43:51', '2026-07-24T07:47:51', '2026-07-24T07:51:51', '2026-07-24T07:53:51'),
    ('SK20260724-041', 'BN041', 'Trịnh Thị Kim Yến', 'NV011', 'PB003', 3, 5, 3, 'Đã xuất thuốc', false, true, true, '2026-07-24T06:09:51', '2026-07-24T06:35:51', '2026-07-24T06:43:51', '2026-07-24T06:51:51', '2026-07-24T06:58:51', '2026-07-24T07:22:51', '2026-07-24T07:32:51', '2026-07-24T07:40:51', '2026-07-24T07:46:51', '2026-07-24T07:48:51'),
    ('SK20260724-042', 'BN010', 'Hồ Minh Nhật', 'NV012', 'PB003', 3, 5, 3, 'Đã xuất thuốc', false, true, false, '2026-07-24T05:42:51', '2026-07-24T06:07:51', '2026-07-24T06:14:51', '2026-07-24T06:22:51', '2026-07-24T06:36:51', '2026-07-24T07:11:51', '2026-07-24T07:16:51', '2026-07-24T07:27:51', '2026-07-24T07:37:51', '2026-07-24T07:43:51'),
    ('SK20260724-043', 'BN015', 'Cao Thị Bảo Ngọc', 'NV013', 'PB007', 3, 5, 3, 'Đã xuất thuốc', false, true, false, '2026-07-24T05:43:51', '2026-07-24T06:06:51', '2026-07-24T06:11:51', '2026-07-24T06:16:51', '2026-07-24T06:28:51', '2026-07-24T07:04:51', '2026-07-24T07:12:51', '2026-07-24T07:21:51', '2026-07-24T07:33:51', '2026-07-24T07:38:51'),
    ('SK20260724-044', 'BN012', 'Dương Văn Tiến', 'NV014', 'PB003', 3, 5, 3, 'Đã xuất thuốc', false, true, false, '2026-07-24T05:34:51', '2026-07-24T05:56:51', '2026-07-24T06:03:51', '2026-07-24T06:12:51', '2026-07-24T06:18:51', '2026-07-24T06:57:51', '2026-07-24T07:12:51', '2026-07-24T07:21:51', '2026-07-24T07:28:51', '2026-07-24T07:33:51'),
    ('SK20260724-045', 'BN017', 'Đinh Thị Hải Yến', 'NV015', 'PB004', 3, 5, 3, 'Đã xuất thuốc', false, true, true, '2026-07-24T05:45:51', '2026-07-24T06:06:51', '2026-07-24T06:13:51', '2026-07-24T06:17:51', '2026-07-24T06:29:51', '2026-07-24T06:55:51', '2026-07-24T07:09:51', '2026-07-24T07:13:51', '2026-07-24T07:21:51', '2026-07-24T07:28:51'),
    ('SK20260724-046', 'BN002', 'Trần Văn Lâm', 'NV001', 'PB005', 3, 5, 3, 'Đã xuất thuốc', false, true, false, '2026-07-24T05:37:51', '2026-07-24T05:56:51', '2026-07-24T06:08:51', '2026-07-24T06:12:51', '2026-07-24T06:19:51', '2026-07-24T06:57:51', '2026-07-24T07:02:51', '2026-07-24T07:10:51', '2026-07-24T07:19:51', '2026-07-24T07:23:51'),
    ('SK20260724-047', 'BN006', 'Vũ Đình Chiến', 'NV002', 'PB006', 3, 6, 3, 'Đã xuất thuốc', false, true, true, '2026-07-24T06:28:51', '2026-07-24T06:46:51', NULL, NULL, NULL, NULL, '2026-07-24T06:57:51', '2026-07-24T07:07:51', '2026-07-24T07:12:51', '2026-07-24T07:18:51'),
    ('SK20260724-048', 'BN025', 'Đoàn Thị Mộng Thu', 'NV003', 'PB004', 3, 6, 3, 'Đã xuất thuốc', false, true, false, '2026-07-24T06:16:51', '2026-07-24T06:33:51', NULL, NULL, NULL, NULL, '2026-07-24T06:51:51', '2026-07-24T07:01:51', '2026-07-24T07:09:51', '2026-07-24T07:14:51'),
    ('SK20260724-049', 'BN037', 'Hồ Thị Diễm My', 'NV004', 'PB003', 3, 6, 3, 'Đã xuất thuốc', false, true, false, '2026-07-24T06:24:51', '2026-07-24T06:40:51', NULL, NULL, NULL, NULL, '2026-07-24T06:53:51', '2026-07-24T06:57:51', '2026-07-24T07:07:51', '2026-07-24T07:09:51'),
    ('SK20260724-050', 'BN013', 'Lý Thị Cẩm Tú', 'NV005', 'PB004', 3, 6, 3, 'Đã xuất thuốc', false, true, false, '2026-07-24T06:13:51', '2026-07-24T06:28:51', NULL, NULL, NULL, NULL, '2026-07-24T06:45:51', '2026-07-24T06:52:51', '2026-07-24T06:56:51', '2026-07-24T07:04:51');
