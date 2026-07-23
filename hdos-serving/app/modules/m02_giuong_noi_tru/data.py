# M02 · Giường bệnh & Nội trú — dữ liệu mẫu (fallback khi warehouse chưa trả lời)
#
# QUY ƯỚC: mọi con số mock ở đây khớp nhau để màn hình đọc được như một bệnh viện
# thật — 769 giường, 546 đang dùng (BOR 71%), 3 ca NEWS2≥5, LOS trung bình 3.5
# ngày, census 03/06. Sửa một chỗ thì sửa cả cụm, đừng để card KPI nói 546 còn
# drawer cộng ra 512.

KPIS = [
    {"label": "BOR toàn viện", "value": 71, "unit": "%", "trend": "Mục tiêu 75–85%", "status": "info"},
    {"label": "Giường đang dùng", "value": "546/769", "trend": "223 trống", "status": "info"},
    {"label": "Sepsis Alert NEWS2≥5", "value": 3, "trend": "2 BN nguy kịch", "status": "critical"},
    {"label": "Dự báo xuất viện", "value": 18, "trend": "AI predict hôm nay", "status": "success"},
]

# Ngày census của cụm mock. Dữ liệu HIS dừng ở ~2026-06 nên đây KHÔNG phải hôm nay.
CENSUS_DATE = "2026-06-03"

# ── Drill-down "BOR toàn viện" ───────────────────────────────────────────────
# 13 khoa nội trú. Tổng: 769 giường / 546 đang dùng = BOR 71%.
BOR_BY_DEPARTMENT = [
    {"name": "Khoa Hồi sức tích cực", "beds": 24, "occupied": 22, "type": "critical"},
    {"name": "Khoa Cấp cứu", "beds": 30, "occupied": 27, "type": "critical"},
    {"name": "Khoa Nội tổng hợp", "beds": 120, "occupied": 96, "type": "med"},
    {"name": "Khoa Tim mạch", "beds": 60, "occupied": 48, "type": "med"},
    {"name": "Khoa Sơ sinh", "beds": 40, "occupied": 31, "type": "peds"},
    {"name": "Khoa Ung bướu", "beds": 65, "occupied": 47, "type": "med"},
    {"name": "Khoa Ngoại tổng hợp", "beds": 90, "occupied": 63, "type": "surg"},
    {"name": "Khoa Sản đẻ", "beds": 80, "occupied": 54, "type": "ob"},
    {"name": "Khoa Nhi", "beds": 70, "occupied": 46, "type": "peds"},
    {"name": "Khoa Thần kinh", "beds": 50, "occupied": 33, "type": "med"},
    {"name": "Khoa Chấn thương chỉnh hình", "beds": 70, "occupied": 41, "type": "surg"},
    {"name": "Khoa Mắt - Tai mũi họng", "beds": 30, "occupied": 17, "type": "surg"},
    {"name": "Khoa Truyền nhiễm", "beds": 40, "occupied": 21, "type": "med"},
]

# ── Drill-down "Giường đang dùng" ────────────────────────────────────────────
# Census 14 ngày, kết thúc đúng CENSUS_DATE với 546/769 (khớp card KPI).
# `nhap_vien` / `xuat_vien` = số đợt vào/ra trong ngày — giải thích vì sao census
# nhích lên hay tụt xuống.
BED_CENSUS = [
    {"ngay": "2026-05-21", "tong_giuong": 769, "dang_dung": 512, "nhap_vien": 74, "xuat_vien": 69},
    {"ngay": "2026-05-22", "tong_giuong": 769, "dang_dung": 519, "nhap_vien": 81, "xuat_vien": 74},
    {"ngay": "2026-05-23", "tong_giuong": 769, "dang_dung": 498, "nhap_vien": 52, "xuat_vien": 73},
    {"ngay": "2026-05-24", "tong_giuong": 769, "dang_dung": 486, "nhap_vien": 44, "xuat_vien": 56},
    {"ngay": "2026-05-25", "tong_giuong": 769, "dang_dung": 527, "nhap_vien": 93, "xuat_vien": 52},
    {"ngay": "2026-05-26", "tong_giuong": 769, "dang_dung": 538, "nhap_vien": 85, "xuat_vien": 74},
    {"ngay": "2026-05-27", "tong_giuong": 769, "dang_dung": 544, "nhap_vien": 79, "xuat_vien": 73},
    {"ngay": "2026-05-28", "tong_giuong": 769, "dang_dung": 551, "nhap_vien": 82, "xuat_vien": 75},
    {"ngay": "2026-05-29", "tong_giuong": 769, "dang_dung": 560, "nhap_vien": 88, "xuat_vien": 79},
    {"ngay": "2026-05-30", "tong_giuong": 769, "dang_dung": 533, "nhap_vien": 57, "xuat_vien": 84},
    {"ngay": "2026-05-31", "tong_giuong": 769, "dang_dung": 505, "nhap_vien": 41, "xuat_vien": 69},
    {"ngay": "2026-06-01", "tong_giuong": 769, "dang_dung": 529, "nhap_vien": 90, "xuat_vien": 66},
    {"ngay": "2026-06-02", "tong_giuong": 769, "dang_dung": 541, "nhap_vien": 84, "xuat_vien": 72},
    {"ngay": "2026-06-03", "tong_giuong": 769, "dang_dung": 546, "nhap_vien": 80, "xuat_vien": 75},
]

# ── Drill-down "Sepsis Alert NEWS2≥5" ────────────────────────────────────────
# TOÀN BỘ LÀ MOCK và sẽ còn là mock cho tới khi có luồng sinh hiệu: HIS KHÔNG
# chấm NEWS2 (không có bảng nhịp thở/SpO2/mạch theo giờ), nên không có nguồn thật
# để map vào — xem docs/HUONG-DAN-INGEST.md.
#
# Đúng 3 dòng có news2 >= 5 (khớp card "Sepsis Alert NEWS2≥5 = 3"), trong đó 2
# dòng >= 7 (khớp trend "2 BN nguy kịch"). Các dòng còn lại điểm thấp để filter
# `min_news2` có cái mà lọc.
SEPSIS_ALERTS = [
    {"mrn": "BN26000412", "ten_benh_nhan": "Nguyễn Văn An", "khoa": "Khoa Hồi sức tích cực",
     "giuong": "ICU-03", "news2": 9, "nhip_tho": 28, "spo2": 89, "mach": 126,
     "huyet_ap_tam_thu": 86, "nhiet_do": 39.1, "y_thuc": "Lơ mơ", "lactate": 4.2,
     "gio_do": "2026-06-03T06:40:00", "xu_huong": "up", "chan_doan": "Viêm phổi nặng · J18.9",
     "ngay_nam_vien": 2, "khang_sinh_gio": 1},
    {"mrn": "BN26000501", "ten_benh_nhan": "Ngô Thị Nga", "khoa": "Khoa Hồi sức tích cực",
     "giuong": "ICU-07", "news2": 7, "nhip_tho": 24, "spo2": 92, "mach": 112,
     "huyet_ap_tam_thu": 94, "nhiet_do": 38.6, "y_thuc": "Tỉnh", "lactate": 2.8,
     "gio_do": "2026-06-03T06:15:00", "xu_huong": "up", "chan_doan": "Nhiễm khuẩn huyết · A41.9",
     "ngay_nam_vien": 1, "khang_sinh_gio": 3},
    {"mrn": "BN26000398", "ten_benh_nhan": "Trần Thị Bình", "khoa": "Khoa Nội tổng hợp",
     "giuong": "NTH-15", "news2": 5, "nhip_tho": 22, "spo2": 94, "mach": 104,
     "huyet_ap_tam_thu": 102, "nhiet_do": 38.2, "y_thuc": "Tỉnh", "lactate": 2.1,
     "gio_do": "2026-06-03T05:50:00", "xu_huong": "flat", "chan_doan": "Nhiễm khuẩn tiết niệu · N39.0",
     "ngay_nam_vien": 4, "khang_sinh_gio": 8},
    {"mrn": "BN26000512", "ten_benh_nhan": "Vũ Quang Huy", "khoa": "Khoa Nội tổng hợp",
     "giuong": "NTH-22", "news2": 4, "nhip_tho": 21, "spo2": 95, "mach": 96,
     "huyet_ap_tam_thu": 118, "nhiet_do": 37.8, "y_thuc": "Tỉnh", "lactate": 1.6,
     "gio_do": "2026-06-03T05:30:00", "xu_huong": "down", "chan_doan": "Đợt cấp COPD · J44.1",
     "ngay_nam_vien": 1, "khang_sinh_gio": 12},
    {"mrn": "BN26000467", "ten_benh_nhan": "Hoàng Văn Em", "khoa": "Khoa Tim mạch",
     "giuong": "TM-11", "news2": 3, "nhip_tho": 19, "spo2": 96, "mach": 88,
     "huyet_ap_tam_thu": 124, "nhiet_do": 37.2, "y_thuc": "Tỉnh", "lactate": 1.3,
     "gio_do": "2026-06-03T05:10:00", "xu_huong": "down", "chan_doan": "NMCT cấp · I21.4",
     "ngay_nam_vien": 5, "khang_sinh_gio": None},
    {"mrn": "BN26000441", "ten_benh_nhan": "Lê Minh Cường", "khoa": "Khoa Ngoại tổng hợp",
     "giuong": "NG-08", "news2": 2, "nhip_tho": 17, "spo2": 98, "mach": 78,
     "huyet_ap_tam_thu": 126, "nhiet_do": 36.9, "y_thuc": "Tỉnh", "lactate": 1.1,
     "gio_do": "2026-06-03T04:55:00", "xu_huong": "flat", "chan_doan": "Viêm ruột thừa · K35.80",
     "ngay_nam_vien": 1, "khang_sinh_gio": 20},
]

# ── Drill-down "LOS trung bình" ──────────────────────────────────────────────
# LOS theo khoa. Trung bình có trọng số (sum(so_dot × los) / sum(so_dot)) ≈ 3.5
# ngày — khớp card KPI. `los_trung_vi` và `so_ca_dai_ngay` chưa có trong
# mart_inpatient_los; giữ mock cho tới khi mart bổ sung cột.
LOS_DETAIL = [
    {"departmentname": "Khoa Hồi sức tích cực", "so_dot_dieu_tri": 812, "los_trung_binh": 6.8,
     "los_trung_vi": 5.0, "so_ca_dai_ngay": 96},
    {"departmentname": "Khoa Ung bướu", "so_dot_dieu_tri": 1104, "los_trung_binh": 5.9,
     "los_trung_vi": 4.5, "so_ca_dai_ngay": 121},
    {"departmentname": "Khoa Truyền nhiễm", "so_dot_dieu_tri": 640, "los_trung_binh": 5.4,
     "los_trung_vi": 4.0, "so_ca_dai_ngay": 58},
    {"departmentname": "Khoa Thần kinh", "so_dot_dieu_tri": 903, "los_trung_binh": 4.6,
     "los_trung_vi": 4.0, "so_ca_dai_ngay": 64},
    {"departmentname": "Khoa Chấn thương chỉnh hình", "so_dot_dieu_tri": 1287,
     "los_trung_binh": 4.1, "los_trung_vi": 3.0, "so_ca_dai_ngay": 88},
    {"departmentname": "Khoa Nội tổng hợp", "so_dot_dieu_tri": 1932, "los_trung_binh": 3.7,
     "los_trung_vi": 3.0, "so_ca_dai_ngay": 112},
    {"departmentname": "Khoa Tim mạch", "so_dot_dieu_tri": 1445, "los_trung_binh": 3.4,
     "los_trung_vi": 3.0, "so_ca_dai_ngay": 71},
    {"departmentname": "Khoa Ngoại tổng hợp", "so_dot_dieu_tri": 1678, "los_trung_binh": 3.1,
     "los_trung_vi": 2.0, "so_ca_dai_ngay": 63},
    {"departmentname": "Khoa Nhi", "so_dot_dieu_tri": 1520, "los_trung_binh": 2.8,
     "los_trung_vi": 2.0, "so_ca_dai_ngay": 40},
    {"departmentname": "Khoa Sơ sinh", "so_dot_dieu_tri": 736, "los_trung_binh": 2.6,
     "los_trung_vi": 2.0, "so_ca_dai_ngay": 33},
    {"departmentname": "Khoa Cấp cứu", "so_dot_dieu_tri": 1190, "los_trung_binh": 1.9,
     "los_trung_vi": 1.0, "so_ca_dai_ngay": 21},
    {"departmentname": "Khoa Sản đẻ", "so_dot_dieu_tri": 1864, "los_trung_binh": 1.8,
     "los_trung_vi": 2.0, "so_ca_dai_ngay": 18},
    {"departmentname": "Khoa Mắt - Tai mũi họng", "so_dot_dieu_tri": 524, "los_trung_binh": 1.5,
     "los_trung_vi": 1.0, "so_ca_dai_ngay": 9},
]
