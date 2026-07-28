#!/usr/bin/env python3
"""Sinh BỘ SEED CỐ ĐỊNH ra `seed/*.csv` — 33 bảng (24 dim + 9 fact) của M01→M04.

Chạy MỘT LẦN rồi commit CSV; từ đó CSV mới là nguồn sự thật, sửa tay trực tiếp
được. Muốn dựng lại bộ khác thì đổi tham số và chạy lại — cùng `--seed` luôn ra
đúng byte cũ (rng tất định, không dùng datetime.now()).

    python tools/seed_build.py                 # ghi vào seed/
    python tools/seed_build.py --out /tmp/x    # thử ra chỗ khác
    python tools/seed_build.py --check         # đối chiếu header với TABLE_SPECS

QUY ƯỚC — hai điều quyết định cách đọc file này:

1. NGÀY NEO CỐ ĐỊNH `ANCHOR` (2026-07-27). Mọi mốc thời gian nằm trong
   [ANCHOR-29, ANCHOR]. Lúc nạp, `seed_reset.py` TỊNH TIẾN toàn bộ sao cho
   ANCHOR = hôm nay, nên màn hình lọc `current_date` luôn có dữ liệu dù reset
   sau bao lâu. Vì thế ở đây cứ viết ngày tuyệt đối cho dễ đọc.

2. Ô TRỐNG = NULL. Loader đổi "" thành JSON null trước khi POST. Quan trọng với
   các cột như `ma_nhan_vien` (ca chưa phân công phải là NULL, không phải chuỗi
   rỗng) — endpoint /emergency-unassigned lọc đúng cái đó.

Danh mục (mã khoa PB001.., trạng thái khám 1/2/3, trạng thái CLS TT_XN_*/TT_HA_*,
sự kiện giường 1/2/3, tai biến & tử vong mã 0 = "Không") giữ ĐÚNG quy ước của các
seed rời trước đây (kcb_spec / seed_cls_m03 / seed_noitru / mockgen_m04 — nay đã gỡ,
file này thay thế toàn bộ) — để không widget nào phải sửa.
"""

import argparse
import csv
import random
from datetime import date, datetime, timedelta
from pathlib import Path

ANCHOR = date(2026, 7, 27)          # ngày neo; loader dịch mốc này về hôm nay
# "Bây giờ" của bộ dữ liệu. Mọi việc còn DỞ DANG (đang chờ khám, đang mổ, chưa
# trả kết quả) đều xảy ra ngay TRƯỚC mốc này, và loader dịch cả phần GIỜ sao cho
# ANCHOR_NOW = lúc chạy reset. Nhờ vậy "chờ 42 phút" vẫn là 42 phút thật, không
# thành số âm (đăng ký ở tương lai) hay vài trăm phút (đăng ký từ sáng sớm).
#
# Chọn 12:00 có lý do: khối "hôm nay" trải 06:00→12:00, nên reset bất kỳ giờ nào
# từ 05:00 tới nửa đêm thì cả khối vẫn nằm trong NGÀY hôm đó. Chỉ reset lúc rạng
# sáng (00:00–05:00) mới đẩy một phần khối sang ngày hôm trước.
ANCHOR_NOW = datetime(2026, 7, 27, 12, 0)
# Cửa sổ lượt khám: ANCHOR-89 .. ANCHOR. 90 ngày vì widget xu hướng của M03 có nút
# 7/30/90 ngày — cửa sổ 14 ngày cũ làm hai nút sau chỉ vẽ được 14 điểm.
KCB_DAYS = 90
DIM_DATE_BACK, DIM_DATE_FWD = 95, 5  # dim_date phủ rộng hơn fact để join không hụt

# ── Danh mục dùng chung (kế thừa từ spec M01 cũ) ──────────────────────────────
DEPTS = [
    ("PB001", "Cấp cứu", "Cấp cứu"),
    ("PB002", "Sản khoa", "Nội trú"),
    ("PB003", "Nhi khoa", "Nội trú"),
    ("PB004", "Ung bướu", "Nội trú"),
    ("PB005", "Tim mạch", "Nội trú"),
    ("PB006", "Khám bệnh", "Ngoại trú"),
    ("PB007", "Nội tổng hợp", "Nội trú"),
]
DEPT_NAME = {ma: ten for ma, ten, _ in DEPTS}
EMERGENCY_DEPT = "PB001"
NON_EMERGENCY = [d for d, _, _ in DEPTS if d != EMERGENCY_DEPT]

TRANG_THAI_KHAM = [(1, "Đang chờ"), (2, "Đang khám"), (3, "Đã khám xong")]
KT_CHO, KT_DANG_KHAM, KT_XONG = 1, 2, 3

TRANG_THAI_XN = [
    (1, "Chờ xét nghiệm"), (2, "Đã lấy mẫu"), (3, "Đang xét nghiệm"),
    (4, "Đã trả kết quả"), (5, "Đã duyệt KQ"), (6, "Đã đăng ký khám (Không có XN)"),
]
XN_TRA_KQ, XN_DUYET, XN_KHONG = 4, 5, 6

TT_THANH_TOAN = [(1, "Chưa tạm ứng"), (2, "Đã tạm ứng"), (3, "Đã thanh toán")]
TT_CHUA_UNG, TT_DA_UNG, TT_DA_TT = 1, 2, 3

YL_CHUA, YL_DA_RA, YL_DA_XUAT = "Chưa có y lệnh", "Đã ra y lệnh", "Đã xuất thuốc"

HO = ["Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Vũ", "Đặng", "Bùi", "Đỗ", "Hồ",
      "Ngô", "Dương", "Lý", "Trịnh", "Cao", "Mai", "Đinh", "Phan", "Võ", "Huỳnh"]
DEM_NAM = ["Văn", "Hữu", "Quang", "Minh", "Đức", "Bá", "Thanh", "Gia"]
DEM_NU = ["Thị", "Thị Ngọc", "Thị Kim", "Thị Thu", "Thị Bích", "Thị Hoài"]
TEN_NAM = ["Khoa", "Đạo", "Trung", "Phước", "Sơn", "Tùng", "Bảo", "Quân", "Hưng",
           "Chiến", "Thắng", "Nhật", "Tiến", "Long", "Cường", "Nghĩa", "Lợi", "Anh",
           "Sáng", "Vinh", "Lộc", "Hoà", "Dũng", "Khôi", "Toàn", "Phúc", "Đông",
           "Hải", "Nam", "Bình", "Khang", "Thịnh"]
TEN_NU = ["Hạnh", "Nguyệt", "Oanh", "Vân", "Lan", "Nhung", "Linh", "Đào", "Duyên",
          "Bích", "Hiền", "Trang", "Thảo", "Tú", "Ngọc", "Yến", "Chi", "Tuyết",
          "Dung", "Thu", "Hân", "Mai", "Ngân", "Quyên", "Đài", "My", "Kiều",
          "Thương", "Trinh", "Phụng", "Hà", "Nhi"]


def ten_nguoi(rng, nam: bool) -> str:
    dem = rng.choice(DEM_NAM if nam else DEM_NU)
    ten = rng.choice(TEN_NAM if nam else TEN_NU)
    return f"{rng.choice(HO)} {dem} {ten}"


# ── Danh mục CLS (kế thừa từ spec M03) ────────────────────────────────────────
# TAT tiêu chuẩn theo NHÓM, đơn vị PHÚT. Cả 3 số đều là GIÁ TRỊ TẠM, chưa phải
# chuẩn đã chốt: spec M03 đánh dấu phần ngưỡng là "No", còn chờ tra quy định Bộ Y
# tế theo hạng bệnh viện (xem `lab_kpis/service.py`).
#
# Vi sinh trước đây để None và màn hình hiện "Chưa có chuẩn"; đổi thành 2880 phút
# (48 giờ) ngày 28/07/2026 theo yêu cầu. Chọn 48h vì nhóm này là nuôi cấy — thời
# gian ủ tính bằng NGÀY chứ không phải phút như 2 nhóm kia, nên không mượn được
# ngưỡng 45–60 của họ; ca `Cấy nước tiểu` trong seed mất 39,7 giờ.
#
# ⚠️ Một số cho cả nhóm vẫn là CẤP SAI đối với Vi sinh: `XN_CUL` (Cấy máu) và
# `XN_URI` (Cấy nước tiểu) khác protocol ủ nên đúng ra phải có ngưỡng riêng từng
# dịch vụ — đúng cách CĐHA đang làm ở `dim_dich_vu_cdha` (CT sọ não 60′, CT ngực
# 90′, X-quang 30′). Điền 2880 vào đây chỉ gỡ được cái NULL, KHÔNG gỡ được chuyện
# mô hình hoá sai cấp. Muốn đúng thì thêm cột ngưỡng vào `dim_xet_nghiem` và lấy
# ngưỡng nhóm làm fallback — việc đó phải sửa hợp đồng ingest nên cần báo trước.
NHOM_XN = [("NHOM_HH", "Huyết học", 60), ("NHOM_SH", "Sinh hóa", 45),
           ("NHOM_VS", "Vi sinh", 2880)]
XET_NGHIEM = [
    ("XN_CBC", "Tổng phân tích tế bào máu", "NHOM_HH", "10^9/L", 4.0, 10.0),
    ("XN_HGB", "Huyết sắc tố", "NHOM_HH", "g/L", 120.0, 160.0),
    ("XN_PLT", "Tiểu cầu", "NHOM_HH", "10^9/L", 150.0, 400.0),
    ("XN_GLU", "Glucose máu", "NHOM_SH", "mmol/L", 3.9, 6.4),
    ("XN_K", "Kali máu", "NHOM_SH", "mmol/L", 3.5, 5.0),
    ("XN_NA", "Natri máu", "NHOM_SH", "mmol/L", 135.0, 145.0),
    ("XN_CRE", "Creatinin", "NHOM_SH", "umol/L", 62.0, 106.0),
    ("XN_TRO", "Troponin I", "NHOM_SH", "ng/mL", 0.0, 0.04),
    ("XN_CUL", "Cấy máu", "NHOM_VS", None, None, None),
    ("XN_URI", "Cấy nước tiểu", "NHOM_VS", None, None, None),
]
NGUONG_CRITICAL = [("XN_K", 2.5, 6.5, "mmol/L"), ("XN_GLU", 2.2, 25.0, "mmol/L"),
                   ("XN_TRO", None, 0.5, "ng/mL"), ("XN_HGB", 70.0, None, "g/L")]
XN_DINH_TINH = {"XN_CUL", "XN_URI"}
NHOM_CDHA = [("MOD_CT", "CT"), ("MOD_MRI", "MRI"), ("MOD_XQ", "X-quang")]
DICH_VU_CDHA = [
    ("CT_SO_NAO", "CT sọ não không cản quang", "MOD_CT", 60),
    ("CT_NGUC", "CT ngực có cản quang", "MOD_CT", 90),
    ("CT_BUNG", "CT bụng tổng quát", "MOD_CT", 90),
    ("MRI_SO_NAO", "MRI sọ não", "MOD_MRI", 120),
    ("MRI_COT_SONG", "MRI cột sống thắt lưng", "MOD_MRI", 120),
    ("XQ_NGUC", "X-quang ngực thẳng", "MOD_XQ", 30),
    ("XQ_CHI", "X-quang chi", "MOD_XQ", 30),
]
# Mã trạng thái CLS phải duy nhất TOÀN BẢNG (một cột khoá dùng chung XN + CĐHA).
TRANG_THAI_CLS = [
    ("TT_XN_CD", "Đã chỉ định", "XN"), ("TT_XN_LM", "Đã lấy mẫu", "XN"),
    ("TT_XN_TH", "Đang thực hiện", "XN"), ("TT_XN_KQ", "Trả kết quả", "XN"),
    ("TT_HA_CD", "Đã chỉ định", "CĐHA"), ("TT_HA_TH", "Đang thực hiện", "CĐHA"),
    ("TT_HA_KQ", "Trả kết quả", "CĐHA"),
]
KHUNG_GIO = [(0, "Ca đêm"), (6, "Ca sáng"), (12, "Ca chiều"), (18, "Ca tối")]

# ── Danh mục nội trú (kế thừa từ spec M02) ────────────────────────────────────
WARD_BEDS = [("PB001", 6), ("PB002", 10), ("PB003", 8),
             ("PB004", 6), ("PB005", 6), ("PB007", 14)]        # tổng 50 giường
TRANG_THAI_DT = [(0, "Xuất viện"), (1, "Đang điều trị")]
TT_XUAT_VIEN, TT_DANG_DT = 0, 1
LOAI_SU_KIEN_GIUONG = [(1, "Gán giường"), (2, "Đổi giường"), (3, "Giải phóng giường")]
SK_GAN, SK_DOI, SK_GIAI_PHONG = 1, 2, 3
LY_DO_DOI = ["Chuyển buồng theo yêu cầu", "Nâng hạng giường dịch vụ",
             "Cách ly theo dõi", "Chuyển sang giường hồi sức"]
LUOT_BASE, EVENT_BASE = 900000, 770000

# ── Danh mục phẫu thuật (kế thừa từ spec M04) ─────────────────────────────────
PHONG_MO = [(f"OR_{i:02d}", f"Phòng mổ {i:02d}") for i in range(1, 9)]
DICH_VU_PT = [
    ("DV_PT01", "Phẫu thuật nội soi tiêu hóa", 60),
    ("DV_PT02", "Phẫu thuật nội soi lấy dị vật phổi - màng phổi", 90),
    ("DV_PT03", "Mổ lấy thai", 45),
    ("DV_PT04", "Phẫu thuật thay van tim", 180),
    ("DV_PT05", "Cắt ruột thừa nội soi", 40),
    ("DV_PT06", "Phẫu thuật kết hợp xương", 120),
    ("DV_PT07", "Cắt u tuyến giáp", 75),
    ("DV_PT08", "Phẫu thuật thoát vị bẹn", 50),
]
TRANG_THAI_PHONG_MO = [(1, "Vệ sinh"), (2, "Sẵn sàng"), (3, "Đang mổ")]
TT_VE_SINH, TT_SAN_SANG, TT_DANG_MO = 1, 2, 3
DVT = [("DVT01", "Cái"), ("DVT02", "Bộ"), ("DVT03", "Chiếc")]
# Mã 0 = "Không" ⇒ MỌI ca đều có giá trị; tỷ lệ tai biến phải đếm `<> 0`.
TAI_BIEN = [(0, "Không"), (1, "Tai biến do phẫu thuật"),
            (2, "Tai biến do gây mê"), (3, "Tai biến do thủ thuật")]
TU_VONG = [(0, "Không"), (1, "Tử vong trên bàn mổ"), (2, "Tử vong sau 24 giờ")]
PP_PTTT = ["Nội soi", "Mổ mở", "Nội soi hỗ trợ", "Vi phẫu"]
PP_VO_CAM = ["Gây mê nội khí quản", "Gây tê tủy sống", "Gây tê tại chỗ", "Gây mê tĩnh mạch"]

# ── Vật tư phòng mổ ───────────────────────────────────────────────────────────
# (mã, tên, nhóm, đơn vị). Đơn vị CHỈ dùng 3 mã của DVT ở trên — thêm "Đôi",
# "Gói", "Sợi" thì phải mở rộng cả dim_dvt lẫn màn hình, nên quy hết về Cái/Bộ/Chiếc.
VAT_TU = [
    ("VT001", "Găng tay phẫu thuật vô khuẩn", "Tiêu hao", "DVT01"),
    ("VT002", "Gạc phẫu thuật", "Tiêu hao", "DVT01"),
    ("VT003", "Săng mổ vô khuẩn", "Tiêu hao", "DVT02"),
    ("VT004", "Áo choàng phẫu thuật vô khuẩn", "Tiêu hao", "DVT01"),
    ("VT005", "Bơm tiêm 10ml", "Tiêu hao", "DVT01"),
    ("VT006", "Chỉ khâu Vicryl 3/0", "Tiêu hao", "DVT03"),
    ("VT007", "Dao mổ", "Tiêu hao", "DVT03"),
    ("VT008", "Kim khâu phẫu thuật", "Tiêu hao", "DVT03"),
    ("VT009", "Băng dán vết mổ", "Tiêu hao", "DVT01"),
    ("VT010", "Ống hút dịch phẫu thuật", "Tiêu hao", "DVT01"),
    ("VT011", "Dây dẫn lưu", "Tiêu hao", "DVT01"),
    ("VT012", "Bộ dụng cụ mổ mở", "Dụng cụ", "DVT02"),
    ("VT013", "Bộ dụng cụ nội soi ổ bụng", "Dụng cụ", "DVT02"),
    ("VT014", "Dao điện đơn cực", "Dụng cụ", "DVT03"),
    ("VT015", "Trocar nội soi", "Tiêu hao", "DVT01"),
    ("VT016", "Clip kẹp mạch máu", "Tiêu hao", "DVT01"),
    ("VT017", "Lưới nhân tạo thoát vị", "Cấy ghép", "DVT01"),
    ("VT018", "Nẹp vít kết hợp xương", "Cấy ghép", "DVT02"),
    ("VT019", "Van tim nhân tạo", "Cấy ghép", "DVT01"),
    ("VT020", "Kim luồn tĩnh mạch 18G", "Tiêu hao", "DVT01"),
]
# Vật tư CA NÀO CŨNG DÙNG, kèm khoảng số lượng. Cố định như nhau cho mọi ca vì
# đây là bộ vô khuẩn cơ bản — dao động chỉ nằm ở số lượng.
VT_CHUNG = [("VT001", 4, 10), ("VT002", 10, 30), ("VT003", 1, 2), ("VT009", 1, 2)]
# Theo PHƯƠNG PHÁP mổ: nội soi cần bộ nội soi + trocar, mổ mở/vi phẫu cần bộ mổ mở.
VT_THEO_PP = {
    "noi_soi": [("VT013", 1, 1), ("VT015", 3, 4)],
    "mo_mo": [("VT012", 1, 1), ("VT007", 1, 2)],
}
# Theo DỊCH VỤ: vật liệu cấy ghép / vật tư đặc thù, mỗi loại mổ một thứ khác nhau.
# Dịch vụ không có tên trong đây thì không phát sinh vật tư đặc thù.
VT_THEO_DV = {
    "DV_PT01": [("VT016", 2, 6)],       # nội soi tiêu hoá — clip cầm máu
    "DV_PT02": [("VT016", 2, 4)],
    "DV_PT03": [("VT006", 2, 4)],       # mổ lấy thai — chỉ khâu
    "DV_PT04": [("VT019", 1, 1)],       # thay van tim
    "DV_PT05": [("VT016", 2, 5)],       # cắt ruột thừa nội soi
    "DV_PT06": [("VT018", 1, 1)],       # kết hợp xương — nẹp vít
    "DV_PT08": [("VT017", 1, 1)],       # thoát vị bẹn — lưới nhân tạo
}
VT_TEN = {m: t for m, t, _, _ in VAT_TU}
VT_DVT = {m: d for m, _, _, d in VAT_TU}

# 10 mốc thời gian của một lượt khám, đúng thứ tự nghiệp vụ.
TIME_COLS_KCB = [
    "time_dang_ky_kham", "time_bat_dau_kham", "time_chi_dinh_cls", "time_lay_mau",
    "time_chay_may_xn", "time_tra_ket_qua_xn", "time_ra_ylenh", "time_thanh_toan",
    "time_xuat_thuoc", "time_hoan_thanh",
]

THU_VN = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật"]
NGAY_LE = {(1, 1), (4, 30), (5, 1), (9, 2)}     # lễ cố định theo ngày/tháng


# ── Tiện ích ──────────────────────────────────────────────────────────────────
def iso(dt: datetime | None) -> str:
    return "" if dt is None else dt.strftime("%Y-%m-%dT%H:%M:%S")


def dkey(d: date | None) -> str:
    return "" if d is None else d.strftime("%Y%m%d")


def b(v: bool) -> str:
    return "true" if v else "false"


def at(d: date, h: int, m: int) -> datetime:
    return datetime(d.year, d.month, d.day, h, m)


# ── Dáng dữ liệu theo ngày ────────────────────────────────────────────────────
#
# Hệ số theo THỨ. Không có cái này thì mọi biểu đồ xu hướng là một đường thẳng
# tắp — Chủ Nhật bằng đúng thứ Ba, thứ mà không bệnh viện nào có. Đây đúng là lỗi
# của bản seed đầu: số ca mỗi ngày là hằng số cứng (21 XN / 17 CĐHA / 18 mổ /
# 18 khám, y hệt cả 13 ngày).
HE_SO_THU = {0: 1.15, 1: 1.05, 2: 1.02, 3: 1.00, 4: 0.95, 5: 0.60, 6: 0.35}


def so_ca_ngay(rng, nen: int, d: date, off: int) -> int:
    """Số ca của một ngày = nền × hệ số thứ × xu hướng tăng nhẹ × nhiễu ±15%.

    `off` = số ngày lùi so với ANCHOR. Xu hướng đi từ 0.9 (xa nhất) tới 1.1
    (gần nhất) để đường biểu đồ có độ dốc thật chứ không chỉ dao động quanh
    một mức phẳng.
    """
    xu_huong = 0.9 + 0.2 * (KCB_DAYS - 1 - off) / max(1, KCB_DAYS - 1)
    n = nen * HE_SO_THU[d.weekday()] * xu_huong * rng.uniform(0.85, 1.15)
    return max(3, round(n))


# Giờ đăng ký khám — KHÔNG rải đều 7–16h. Phòng khám dồn đầu giờ sáng (bệnh nhân
# nhịn ăn để lấy máu), giảm dần, nghỉ trưa, rồi một đợt nhỏ đầu giờ chiều. Rải đều
# là dấu hiệu máy sinh dễ thấy nhất trên biểu đồ theo giờ — và vì `time_chi_dinh_cls`
# suy ra từ mốc này nên giờ chỉ định xét nghiệm cũng phẳng theo.
GIO_KHAM = [(7, 20), (8, 22), (9, 15), (10, 10), (11, 6),
            (13, 9), (14, 7), (15, 6), (16, 5)]


def gio_dang_ky(rng) -> tuple[int, int]:
    gio = rng.choices([g for g, _ in GIO_KHAM], weights=[w for _, w in GIO_KHAM])[0]
    return gio, rng.randint(0, 59)


# Tần suất chỉ định từng xét nghiệm. Rút đều 10 loại (bản trước) cho ra "Cấy máu"
# 11.3% — ngang Tiểu cầu, trong khi cấy máu chỉ định khi NGHI NHIỄM KHUẨN nên thực
# tế chỉ vài phần trăm. Trọng số ở đây theo thứ tự phổ biến thật của khối ngoại trú.
TRONG_SO_XN = {
    "XN_CBC": 22, "XN_GLU": 18, "XN_CRE": 13, "XN_K": 11, "XN_NA": 10,
    "XN_HGB": 9, "XN_PLT": 8, "XN_TRO": 5, "XN_CUL": 3, "XN_URI": 1,
}


def tat_quanh_chuan(rng, chuan: int | None) -> int:
    """Thời lượng (phút) của một ca CLS, RÚT QUANH CHUẨN của chính nhóm đó.

    Bản seed đầu rút mọi ca từ một khoảng cố định, không đọc `tat_tieu_chuan_phut`
    — nên cả ba nhóm đều ~77 phút bất kể chuẩn là 60, 45 hay không có, và Sinh hóa
    chỉ 13.7% ca đạt chuẩn: card TAT đỏ vĩnh viễn, không có ca nào để test nhánh
    "đạt chuẩn".

    Phân bố ở đây: ~70% đạt chuẩn, ~25% vượt vừa, ~5% đuôi chậm. Có cả xanh lẫn đỏ.

    `chuan = None` là VI SINH: nuôi cấy 24–72 GIỜ, không phải phút. Chính vì mốc
    trả kết quả của nó rơi sang ngày hôm sau mà `common/repository.py` phải neo
    ngày báo cáo theo `t_chi_dinh` — seed cũ trả vi sinh trong 77 phút nên không
    tái hiện được tình huống đó.
    """
    if chuan is None:
        return rng.randint(24 * 60, 72 * 60)
    r = rng.random()
    if r < 0.70:
        return max(5, int(chuan * rng.uniform(0.45, 1.00)))
    if r < 0.95:
        return int(chuan * rng.uniform(1.00, 1.60))
    return int(chuan * rng.uniform(1.60, 2.60))


# ── DIM ───────────────────────────────────────────────────────────────────────
def gen_dims(rng) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}

    beds_per_ward = dict(WARD_BEDS)
    out["dim_phong_ban"] = [
        {"ma_phong_ban": ma, "ten_phong_ban": ten, "loai_phong_ban": loai,
         "so_giuong": beds_per_ward.get(ma, 0)}
        for ma, ten, loai in DEPTS
    ]

    # 50 bệnh nhân BN001..BN050
    benh_nhan = []
    for i in range(1, 51):
        nam = rng.random() < 0.48
        tuoi = rng.randint(1, 88)
        sinh = date(ANCHOR.year - tuoi, rng.randint(1, 12), rng.randint(1, 28))
        benh_nhan.append({
            "ma_benh_nhan": f"BN{i:03d}",
            "ten_benh_nhan": ten_nguoi(rng, nam),
            "gioi_tinh": "Nam" if nam else "Nữ",
            "ngay_sinh": sinh.isoformat(),
            "dia_chi": f"Số {rng.randint(1, 200)}, {rng.choice(['P. Cầu Giấy', 'P. Đống Đa', 'P. Hai Bà Trưng', 'P. Thanh Xuân', 'P. Hoàng Mai', 'P. Long Biên'])}, Hà Nội",
            "so_dien_thoai": f"09{rng.randint(10000000, 99999999)}",
            "so_bhyt": f"DN{rng.randint(1, 4)}{rng.randint(10, 99)}{rng.randint(100000000, 999999999)}",
        })
    out["dim_benh_nhan"] = benh_nhan

    # 50 nhân viên NV001..NV050, chia vai trò đủ cho M01 (khám), M03 (XN/CĐHA),
    # M04 (kíp mổ + kíp mê). Vai trò viết theo chú thích trong silver.TABLE_SPECS.
    vai_tro_plan = (["BS điều trị"] * 20 + ["BS phẫu thuật"] * 8 + ["BS gây mê"] * 5
                    + ["BS đọc"] * 4 + ["KTV"] * 5 + ["Điều dưỡng"] * 8)
    # Khoa chia VÒNG TRÒN theo từng vai trò, không bốc ngẫu nhiên: bốc ngẫu nhiên
    # thì có khoa không còn bác sĩ điều trị nào, và lượt khám của khoa đó buộc phải
    # mượn bác sĩ khoa khác — soi ra ngay là dữ liệu bịa.
    ma_khoa_list = [d for d, _, _ in DEPTS]
    dem_vai_tro: dict[str, int] = {}
    nhan_vien = []
    for i, vt in enumerate(vai_tro_plan, start=1):
        nam = rng.random() < 0.55
        k = dem_vai_tro.get(vt, 0)
        dem_vai_tro[vt] = k + 1
        khoa = ma_khoa_list[k % len(ma_khoa_list)]
        nhan_vien.append({
            "ma_nhan_vien": f"NV{i:03d}",
            "ten_nhan_vien": ten_nguoi(rng, nam),
            "vai_tro": vt,
            "khoa": DEPT_NAME[khoa],
            "ma_khoa": khoa,
            "gioi_tinh": "Nam" if nam else "Nữ",
        })
    out["dim_nhan_vien"] = nhan_vien

    out["dim_trang_thai_xn"] = [{"trang_thai_xn_id": i, "trang_thai_xn_desc": t}
                                for i, t in TRANG_THAI_XN]
    out["dim_tt_thanh_toan"] = [{"ma_tt_thanh_toan": i, "ma_thanh_toan_decs": t}
                                for i, t in TT_THANH_TOAN]
    out["dim_trang_thai_kham"] = [{"trang_thai_kham_id": i, "trang_thai_kham_desc": t}
                                  for i, t in TRANG_THAI_KHAM]

    # dim_date phủ rộng hơn cửa sổ fact để mọi date_key đều join được.
    dim_date = []
    for off in range(-DIM_DATE_BACK, DIM_DATE_FWD + 1):
        d = ANCHOR + timedelta(days=off)
        dim_date.append({
            "ngay_key": dkey(d), "ngay_day_du": d.isoformat(), "ngay": d.day,
            "thang": d.month, "quy": (d.month - 1) // 3 + 1, "nam": d.year,
            "thu_trong_tuan": THU_VN[d.weekday()],
            "is_cuoi_tuan": b(d.weekday() >= 5),
            "is_ngay_le": b((d.month, d.day) in NGAY_LE),
        })
    out["dim_date"] = dim_date

    out["dim_time"] = [
        {"time_key": h * 100, "gio": h, "phut": 0,
         "khung_gio": next(t for g, t in reversed(KHUNG_GIO) if h >= g)}
        for h in range(24)
    ]

    out["dim_loai_su_kien_giuong"] = [
        {"loai_su_kien_giuong_id": i, "ten_loai_su_kien_giuong": t}
        for i, t in LOAI_SU_KIEN_GIUONG]
    out["dim_trang_thai_dt"] = [{"trang_thai_dt_id": i, "ten_trang_thai_dt": t}
                                for i, t in TRANG_THAI_DT]

    out["dim_nhom_xn"] = [{"ma_nhom_xn": m, "ten_nhom_xn": t,
                           "tat_tieu_chuan_phut": "" if p is None else p}
                          for m, t, p in NHOM_XN]
    out["dim_xet_nghiem"] = [
        {"ma_dv_xn": m, "ten_xn": t, "ma_nhom_xn": n,
         "don_vi": dv or "", "ref_low": "" if lo is None else lo,
         "ref_high": "" if hi is None else hi}
        for m, t, n, dv, lo, hi in XET_NGHIEM]
    out["dim_nguong_critical"] = [
        {"ma_xn": m, "critical_low": "" if lo is None else lo,
         "critical_high": "" if hi is None else hi, "don_vi": dv}
        for m, lo, hi, dv in NGUONG_CRITICAL]
    out["dim_nhom_dv_cdha"] = [{"ma_nhom_dv_cdha": m, "ten_nhom_dv_cdha": t}
                               for m, t in NHOM_CDHA]
    out["dim_dich_vu_cdha"] = [
        {"ma_dv_cdha": m, "ten_dv_cdha": t, "ma_modality": mod, "tat_tieu_chuan_phut": p}
        for m, t, mod, p in DICH_VU_CDHA]
    out["dim_trang_thai_cls"] = [{"ma_trang_thai": m, "ten_trang_thai": t, "loai": l}
                                 for m, t, l in TRANG_THAI_CLS]

    out["dim_phong_mo"] = [{"ma_phong_mo": m, "ten_phong_mo": t} for m, t in PHONG_MO]
    out["dim_dich_vu"] = [{"ma_dv_phau_thuat": m, "ten_dv_phau_thuat": t,
                           "time_tieu_chuan_phau_thuat": p} for m, t, p in DICH_VU_PT]
    out["dim_trang_thai_phong_mo"] = [
        {"ma_trang_thai_phong_mo": i, "ten_trang_thai_phong_mo": t}
        for i, t in TRANG_THAI_PHONG_MO]
    out["dim_dvt"] = [{"dvt_ma": m, "dvt_ten": t} for m, t in DVT]
    out["dim_vat_tu"] = [{"ma_vat_tu": m, "ten_vat_tu": t, "nhom_vat_tu": n, "dvt_ma": d}
                         for m, t, n, d in VAT_TU]
    out["dim_tai_bien"] = [{"ma_tt_tai_bien": i, "mo_ta_tt_tai_bien": t}
                           for i, t in TAI_BIEN]
    out["dim_tu_vong"] = [{"ma_tinh_trang_tv": i, "mo_ta_tinh_trang_tv": t}
                          for i, t in TU_VONG]
    return out


# ── FACT M01: lượt khám ───────────────────────────────────────────────────────
def gen_kcb(rng, dims) -> list[dict]:
    """300 lượt khám / 14 ngày. Ngày ANCHOR để dở dang, các ngày trước xong hết.

    Ba nhóm trạng thái của ngày hôm nay khớp đúng cách m01 đếm:
      1 Đang chờ → CHƯA vào khám ⇒ ma_nhan_vien NULL, time_bat_dau_kham NULL
      2 Đang khám → có bác sĩ, chưa hoàn thành
      3 Đã khám xong → đủ 10 mốc time_*
    `is_phan_cong_KCB=false` chỉ đi cùng nhóm 1 — /emergency-unassigned lọc
    (is_ca_cap_cuu AND NOT is_phan_cong_KCB) nên nhóm này phải có ca cấp cứu.
    """
    bac_si = [n["ma_nhan_vien"] for n in dims["dim_nhan_vien"]
              if n["vai_tro"] == "BS điều trị"]
    # Bác sĩ khám phải LÀ NGƯỜI CỦA KHOA đó. Bốc ngẫu nhiên toàn viện (bản trước)
    # cho ra chỉ ~1/7 lượt có bác sĩ đúng khoa — đúng bằng xác suất ngẫu nhiên, và
    # kéo theo mọi chỉ định CLS sinh từ lượt khám cũng lệch khoa.
    bs_theo_khoa: dict[str, list[str]] = {}
    for n in dims["dim_nhan_vien"]:
        if n["vai_tro"] == "BS điều trị":
            bs_theo_khoa.setdefault(n["ma_khoa"], []).append(n["ma_nhan_vien"])
    bn = dims["dim_benh_nhan"]
    rows, stt = [], 0

    def one(d: date, trang_thai: int, cap_cuu: bool,
            dang_ky: datetime | None = None) -> dict:
        nonlocal stt
        stt += 1
        p = rng.choice(bn)
        dept = EMERGENCY_DEPT if cap_cuu else rng.choice(NON_EMERGENCY)
        if dang_ky is None:
            dang_ky = at(d, *gio_dang_ky(rng))
        co_xn = rng.random() < 0.55

        r = {
            "so_kham_benh_id": f"SK{d.strftime('%Y%m%d')}-{stt:04d}",
            "benh_nhan_ma": p["ma_benh_nhan"], "benh_nhan_ten": p["ten_benh_nhan"],
            "ma_nhan_vien": "", "ma_phong_ban": dept,
            "trang_thai_kham_id": trang_thai,
            "trang_thai_xn_id": XN_KHONG, "ma_tt_thanh_toan": TT_CHUA_UNG,
            "trang_thai_ylenh_thuoc": YL_CHUA,
            "is_ca_cap_cuu": b(cap_cuu), "is_phan_cong_KCB": b(True),
            "trang_thai_nhap_vien": b(False),
            "time_dang_ky_kham": iso(dang_ky),
        }
        for c in ("time_bat_dau_kham", "time_chi_dinh_cls", "time_lay_mau",
                  "time_chay_may_xn", "time_tra_ket_qua_xn", "time_ra_ylenh",
                  "time_thanh_toan", "time_xuat_thuoc", "time_hoan_thanh"):
            r[c] = ""

        if trang_thai == KT_CHO:
            # Chưa vào khám: chưa có bác sĩ, chưa phân công.
            r["is_phan_cong_KCB"] = b(False)
            return r

        bat_dau = dang_ky + timedelta(minutes=rng.randint(15, 71))
        r["ma_nhan_vien"] = rng.choice(bs_theo_khoa.get(dept) or bac_si)
        r["time_bat_dau_kham"] = iso(bat_dau)

        if trang_thai == KT_DANG_KHAM:
            r["ma_tt_thanh_toan"] = TT_DA_UNG
            if co_xn:
                cls = bat_dau + timedelta(minutes=rng.randint(5, 12))
                lay_mau = cls + timedelta(minutes=rng.randint(4, 10))
                r["time_chi_dinh_cls"], r["time_lay_mau"] = iso(cls), iso(lay_mau)
                r["trang_thai_xn_id"] = 2
            return r

        # KT_XONG — đủ mốc, thứ tự nghiệp vụ không được đảo.
        t = bat_dau
        if co_xn:
            t += timedelta(minutes=rng.randint(5, 12));  r["time_chi_dinh_cls"] = iso(t)
            t += timedelta(minutes=rng.randint(4, 10));  r["time_lay_mau"] = iso(t)
            t += timedelta(minutes=rng.randint(5, 15));  r["time_chay_may_xn"] = iso(t)
            t += timedelta(minutes=rng.randint(20, 45)); r["time_tra_ket_qua_xn"] = iso(t)
            t += timedelta(minutes=rng.randint(5, 15))
            r["trang_thai_xn_id"] = rng.choice([XN_TRA_KQ, XN_DUYET])
        else:
            t += timedelta(minutes=rng.randint(8, 20))
        r["time_ra_ylenh"] = iso(t)
        t += timedelta(minutes=rng.randint(3, 12));  r["time_thanh_toan"] = iso(t)
        t += timedelta(minutes=rng.randint(4, 12));  r["time_xuat_thuoc"] = iso(t)
        t += timedelta(minutes=rng.randint(2, 8));   r["time_hoan_thanh"] = iso(t)
        r["ma_tt_thanh_toan"] = TT_DA_TT
        r["trang_thai_ylenh_thuoc"] = YL_DA_XUAT
        # ~14% lượt dẫn tới nhập viện — cầu nối M01 → M02.
        r["trang_thai_nhap_vien"] = b(rng.random() < 0.14)
        return r

    def khong_vuot_now(r: dict) -> dict:
        """Kéo cả hàng lùi lại nếu mốc cuối vượt ANCHOR_NOW.

        Timeline dựng bằng các khoảng ngẫu nhiên nên tổng độ dài không cố định;
        thà dịch cả hàng còn hơn cắt cụt một mốc — cắt là hỏng thứ tự nghiệp vụ.
        """
        moc = [datetime.fromisoformat(r[c]) for c in TIME_COLS_KCB if r[c]]
        if not moc or max(moc) <= ANCHOR_NOW:
            return r
        lui = max(moc) - ANCHOR_NOW + timedelta(minutes=rng.randint(1, 20))
        for c in TIME_COLS_KCB:
            if r[c]:
                r[c] = iso(datetime.fromisoformat(r[c]) - lui)
        return r

    # Hôm nay: 66 lượt, đủ ba trạng thái; trong 16 ca đang chờ có 6 ca cấp cứu
    # chưa phân công để /emergency-unassigned không rỗng.
    #
    # Ca CÒN DỞ neo vào ANCHOR_NOW chứ không rải giờ ngẫu nhiên: "chờ khám" đo
    # bằng (bây giờ − giờ đăng ký), nên đăng ký phải nằm ngay trước "bây giờ" thì
    # số phút chờ mới ra 15–71' như KPI mong đợi.
    for i in range(16):
        rows.append(one(ANCHOR, KT_CHO, cap_cuu=i < 6,
                        dang_ky=ANCHOR_NOW - timedelta(minutes=rng.randint(15, 71))))
    for i in range(14):
        # Đang khám: đã vào phòng rồi, trước đó còn chờ 15–71'.
        rows.append(khong_vuot_now(one(
            ANCHOR, KT_DANG_KHAM, cap_cuu=i < 2,
            dang_ky=ANCHOR_NOW - timedelta(minutes=rng.randint(40, 130)))))
    for i in range(36):
        # Đã xong: cả hành trình kết thúc trước ANCHOR_NOW.
        rows.append(khong_vuot_now(one(
            ANCHOR, KT_XONG, cap_cuu=i < 4,
            dang_ky=ANCHOR_NOW - timedelta(minutes=rng.randint(240, 420)))))

    # 13 ngày trước: 18 lượt/ngày, đã xong hết (2 ca cấp cứu mỗi ngày).
    # Các ngày trước: số lượt theo dáng thật (T2 đông, cuối tuần thưa) chứ không
    # phải hằng số — xem `so_ca_ngay`. Ngày neo giữ nguyên 66 lượt vì thành phần
    # 16/14/36 của nó được chọn có chủ ý cho các card realtime.
    for off in range(1, KCB_DAYS):
        d = ANCHOR - timedelta(days=off)
        n_day = so_ca_ngay(rng, 21, d, off)
        for i in range(n_day):
            # ~11% ca cấp cứu mỗi ngày, tối thiểu 1.
            rows.append(one(d, KT_XONG, cap_cuu=i < max(1, round(n_day * 0.11))))
    return rows


# ── FACT M02: nội trú & giường ────────────────────────────────────────────────
def gen_noi_tru(rng, dims):
    """170 lượt điều trị → 300 sự kiện giường → 300 dòng snapshot giường/ngày.

    Ràng buộc mà m02 dựa vào:
      · BOR đếm giường có sự kiện CÒN MỞ (time_ket_thuc_nam NULL) ⇒ mỗi giường
        chỉ được có TỐI ĐA MỘT sự kiện mở, và dim_giuong_benh.is_su_dung phải
        khớp đúng tập giường đó.
      · Còn nằm ⇒ trang_thai = 1, time_ra_vien NULL. Ra viện ⇒ trang_thai = 0.
      · is_nguy_kich chỉ bật cho ca CÒN NẰM.
    """
    beds, i = [], 0
    for ward, n in WARD_BEDS:
        so_khoa = int(ward[2:])
        for k in range(n):
            i += 1
            beds.append({
                "ma": f"G{i:03d}", "buong": f"P{so_khoa}{k // 4 + 1:02d}", "ward": ward,
                "loai": "Hồi sức" if ward == "PB001" else ("Dịch vụ" if k % 4 == 3 else "Thường"),
            })

    bs_dt = [n["ma_nhan_vien"] for n in dims["dim_nhan_vien"] if n["vai_tro"] == "BS điều trị"]
    bn = dims["dim_benh_nhan"]

    N_OPEN, N_CLOSED = 40, 130          # 40 ca còn nằm + 130 ca đã ra viện = 170
    open_beds = rng.sample(beds, N_OPEN)   # mỗi giường mở tối đa 1 lượt
    dieu_tri, su_kien = [], []
    luot_id, ev_id = LUOT_BASE, EVENT_BASE

    # Ca CÒN NẰM — vào viện rải rác 1..18 ngày trước, chưa ra.
    for bed in open_beds:
        luot_id += 1
        p = rng.choice(bn)
        vao = at(ANCHOR - timedelta(days=rng.randint(0, 18)), rng.randint(0, 23), rng.randint(0, 59))
        so_ngay = round((datetime(ANCHOR.year, ANCHOR.month, ANCHOR.day, 23, 59) - vao).total_seconds() / 86400, 2)
        dieu_tri.append({
            "luot_dieu_tri_id": luot_id, "ma_benh_nhan": p["ma_benh_nhan"],
            "ma_phong_ban": bed["ward"], "ma_bac_si_dt": rng.choice(bs_dt),
            "ma_giuong_benh": bed["ma"], "time_nhap_vien_dt": iso(vao),
            "trang_thai": TT_DANG_DT, "time_ra_vien": "", "so_ngay_dt": so_ngay,
            "is_nguy_kich": b(rng.random() < 0.12),
        })
        ev_id += 1
        su_kien.append({
            "thay_doi_giuong_id": ev_id, "luot_dieu_tri_id": luot_id,
            "ma_benh_nhan": p["ma_benh_nhan"], "loai_su_kien_giuong_id": SK_GAN,
            "ma_phong_ban": bed["ward"], "ma_giuong_benh": bed["ma"],
            "time_bat_dau_nam": iso(vao), "time_ket_thuc_nam": "",
            "so_ngay_dt": so_ngay, "reason": "Nhập viện nội trú",
        })

    # Ca ĐÃ RA VIỆN — sự kiện đều đã đóng nên không ảnh hưởng BOR.
    for _ in range(N_CLOSED):
        luot_id += 1
        p = rng.choice(bn)
        bed = rng.choice(beds)
        vao = at(ANCHOR - timedelta(days=rng.randint(3, 29)), rng.randint(0, 23), rng.randint(0, 59))
        ra = vao + timedelta(days=rng.randint(1, 14), hours=rng.randint(0, 23))
        if ra > datetime(ANCHOR.year, ANCHOR.month, ANCHOR.day, 23, 59):
            ra = datetime(ANCHOR.year, ANCHOR.month, ANCHOR.day, rng.randint(8, 17), 0)
        so_ngay = round((ra - vao).total_seconds() / 86400, 2)
        dieu_tri.append({
            "luot_dieu_tri_id": luot_id, "ma_benh_nhan": p["ma_benh_nhan"],
            "ma_phong_ban": bed["ward"], "ma_bac_si_dt": rng.choice(bs_dt),
            "ma_giuong_benh": bed["ma"], "time_nhap_vien_dt": iso(vao),
            "trang_thai": TT_XUAT_VIEN, "time_ra_vien": iso(ra), "so_ngay_dt": so_ngay,
            "is_nguy_kich": b(False),
        })
        for loai, reason in ((SK_GAN, "Nhập viện nội trú"), (SK_GIAI_PHONG, "Ra viện")):
            ev_id += 1
            su_kien.append({
                "thay_doi_giuong_id": ev_id, "luot_dieu_tri_id": luot_id,
                "ma_benh_nhan": p["ma_benh_nhan"], "loai_su_kien_giuong_id": loai,
                "ma_phong_ban": bed["ward"], "ma_giuong_benh": bed["ma"],
                "time_bat_dau_nam": iso(vao), "time_ket_thuc_nam": iso(ra),
                "so_ngay_dt": so_ngay, "reason": reason,
            })

    dang_nam = {b_["ma"] for b_ in open_beds}
    dim_giuong = [{"ma_giuong_benh": x["ma"], "ma_buong": x["buong"],
                   "loai_giuong": x["loai"], "is_su_dung": b(x["ma"] in dang_nam)}
                  for x in beds]

    # Snapshot 50 giường × 6 ngày gần nhất. luot_dieu_tri_id/ma_benh_nhan_key để
    # trống khi giường trống — cột nullable, đúng ý spec.
    open_by_bed = {r["ma_giuong_benh"]: r for r in dieu_tri if r["trang_thai"] == TT_DANG_DT}
    snapshots, skey = [], 1
    for off in range(5, -1, -1):
        d = ANCHOR - timedelta(days=off)
        for x in beds:
            lt = open_by_bed.get(x["ma"])
            dung = lt is not None and datetime.fromisoformat(lt["time_nhap_vien_dt"]).date() <= d
            snapshots.append({
                "snapshot_key": skey, "ngay_key": dkey(d),
                "ma_giuong_benh_key": x["ma"], "ma_phong_ban": x["ward"],
                "da_su_dung_flag": b(dung),
                "ma_benh_nhan_key": lt["ma_benh_nhan"] if dung else "",
                "luot_dieu_tri_id": lt["luot_dieu_tri_id"] if dung else "",
                "so_gio_su_dung": 24.0 if dung else 0.0,
            })
            skey += 1
    return dim_giuong, dieu_tri, su_kien, snapshots


def chon_panel(rng, n: int) -> list[str]:
    """Chọn n chỉ số KHÁC NHAU cho một phiếu, theo tần suất chỉ định thật."""
    ma, w = list(TRONG_SO_XN), list(TRONG_SO_XN.values())
    chon: list[str] = []
    while len(chon) < n and ma:
        x = rng.choices(ma, weights=w)[0]
        i = ma.index(x)
        ma.pop(i); w.pop(i)
        chon.append(x)
    return chon


# ── FACT M03: xét nghiệm & CĐHA & PACS ────────────────────────────────────────
def gen_cls(rng, dims, kcb_rows, dieu_tri):
    """CLS sinh TỪ lượt khám và lượt nội trú, KHÔNG sinh rời.

    Bản trước rút mọi thuộc tính độc lập (bệnh nhân random, khoa random, bác sĩ
    random, giờ random) nên dữ liệu "đúng cấu trúc mà sai đời": chỉ 36% ca XN có
    lượt khám cùng ngày, 11% ca có khoa chỉ định trùng khoa của bác sĩ chỉ định
    (đúng bằng 1/7 — tức ngẫu nhiên thuần), và mỗi phiếu chỉ định vỏn vẹn 1 chỉ số.

    Nay một lượt khám có `time_chi_dinh_cls` = MỘT PHIẾU, gồm 1–4 chỉ số. Bệnh
    nhân, khoa, bác sĩ và giờ chỉ định lấy thẳng từ lượt đó, nên mọi liên kết tự
    đúng và giờ chỉ định thừa hưởng luôn dáng giờ của phòng khám.
    """
    xn_by_ma = {x[0]: x for x in XET_NGHIEM}
    crit_by_ma = {c[0]: c for c in NGUONG_CRITICAL}
    nhom_tat = {n[0]: n[2] for n in NHOM_XN}
    bs_doc = [n["ma_nhan_vien"] for n in dims["dim_nhan_vien"] if n["vai_tro"] == "BS đọc"]
    bs_theo_khoa: dict[str, list[str]] = {}
    for n in dims["dim_nhan_vien"]:
        if n["vai_tro"] == "BS điều trị":
            bs_theo_khoa.setdefault(n["ma_khoa"], []).append(n["ma_nhan_vien"])
    moi_bs = [n["ma_nhan_vien"] for n in dims["dim_nhan_vien"] if n["vai_tro"] == "BS điều trị"]
    ten_bn = {p["ma_benh_nhan"]: p["ten_benh_nhan"] for p in dims["dim_benh_nhan"]}

    def bs_cua_khoa(khoa):
        return rng.choice(bs_theo_khoa.get(khoa) or moi_bs)

    ket_qua, kq_id, phieu_seq = [], 1, 0
    for v in kcb_rows:
        if not v["time_chi_dinh_cls"]:
            continue
        phieu_seq += 1
        chi_dinh_goc = datetime.fromisoformat(v["time_chi_dinh_cls"])
        lay_mau_goc = (datetime.fromisoformat(v["time_lay_mau"])
                       if v["time_lay_mau"] else
                       chi_dinh_goc + timedelta(minutes=rng.randint(5, 25)))
        ngay = chi_dinh_goc.date()
        ma_phieu = f"PCD{ngay.strftime('%Y%m%d')}{phieu_seq:04d}"
        ma_mau = f"MAU{ngay.strftime('%Y%m%d')}{phieu_seq:04d}"
        # Bác sĩ của lượt khám; lượt chưa phân công thì lấy BS cùng khoa.
        bs = v["ma_nhan_vien"] or bs_cua_khoa(v["ma_phong_ban"])

        for ma_xn in chon_panel(rng, rng.choices([1, 2, 3, 4], weights=[40, 32, 20, 8])[0]):
            _, ten, nhom, don_vi, lo, hi = xn_by_ma[ma_xn]
            lay_mau = lay_mau_goc
            tat_phut = tat_quanh_chuan(rng, nhom_tat[nhom])
            thuc_hien = lay_mau + timedelta(minutes=max(5, int(tat_phut * rng.uniform(0.25, 0.6))))
            tra = lay_mau + timedelta(minutes=tat_phut)
            if thuc_hien > ANCHOR_NOW:
                thuc_hien = None
            if tra > ANCHOR_NOW:
                tra = None
            xong = tra is not None
            trang_thai_xn = ("TT_XN_KQ" if xong else "TT_XN_TH" if thuc_hien else "TT_XN_LM")

            dinh_tinh = ma_xn in XN_DINH_TINH
            crit = crit_by_ma.get(ma_xn)
            gia_tri, bat_thuong, nguy_kich = "", False, False
            if xong and not dinh_tinh and lo is not None:
                if rng.random() < 0.12:
                    # Bất thường có CẢ HAI PHÍA — bản trước chỉ đẩy lên cao, nên
                    # không bao giờ có ca thiếu máu / hạ kali, vốn phổ biến hơn.
                    if rng.random() < 0.55:
                        gia_tri = round(hi * rng.uniform(1.05, 1.5), 2)
                        nguy_kich = bool(crit and crit[2] is not None and gia_tri > crit[2])
                    else:
                        gia_tri = round(max(0.0, lo * rng.uniform(0.45, 0.92)), 2)
                        nguy_kich = bool(crit and crit[1] is not None and gia_tri < crit[1])
                    bat_thuong = True
                else:
                    gia_tri = round(rng.uniform(lo, hi), 2)
            ket_qua.append({
                "id_kq_xn": kq_id, "ma_benh_nhan": v["benh_nhan_ma"], "ma_xn": ma_xn,
                "ma_bs_dieu_tri": bs,
                "ma_khoa_cd": v["ma_phong_ban"],
                "ma_trang_thai_cls": trang_thai_xn,
                # date_key_tra_kq theo NGÀY CỦA t_tra_kq: vi sinh nuôi cấy 24–72h
                # nên nó khác ngày chỉ định.
                "date_key_chi_dinh": dkey(ngay),
                "date_key_tra_kq": dkey(tra.date()) if xong else "",
                "ma_mau": ma_mau, "ma_phieu_cd": ma_phieu,
                "gia_tri_so": gia_tri,
                "gia_tri_text": (rng.choice(["Âm tính", "Dương tính"]) if (xong and dinh_tinh) else ""),
                "don_vi": don_vi or "",
                "ref_low": "" if lo is None else lo, "ref_high": "" if hi is None else hi,
                "critical_low": "" if not crit or crit[1] is None else crit[1],
                "critical_high": "" if not crit or crit[2] is None else crit[2],
                "is_critical": b(nguy_kich), "is_abnormal": b(bat_thuong),
                "t_chi_dinh": iso(chi_dinh_goc), "t_lay_mau": iso(lay_mau),
                "t_thuc_hien": iso(thuc_hien), "t_tra_kq": iso(tra),
                "tat_phut": int((tra - lay_mau).total_seconds() // 60) if tra else "",
            })
            kq_id += 1


    # CĐHA cũng bám vào ca thật: một phần từ lượt khám ngoại trú có chỉ định CLS,
    # phần lớn từ lượt NỘI TRÚ (bệnh nhân nằm viện được chụp nhiều hơn hẳn). Khoa
    # chỉ định lấy từ chính lượt đó; `ma_bs_doc` là bác sĩ ĐỌC phim nên vẫn là bác
    # sĩ chẩn đoán hình ảnh, không phải bác sĩ chỉ định.
    #
    # Tần suất dịch vụ theo thực tế: X-quang áp đảo, MRI hiếm nhất.
    dv_w = {"XQ_NGUC": 28, "XQ_CHI": 17, "CT_SO_NAO": 15, "CT_NGUC": 11,
            "CT_BUNG": 11, "MRI_SO_NAO": 10, "MRI_COT_SONG": 8}
    dv_by_ma = {d[0]: d for d in DICH_VU_CDHA}

    cdha, id_cd = [], 1

    def them_cdha(ma_bn, khoa, chi_dinh):
        nonlocal id_cd
        ma_dv = rng.choices(list(dv_w), weights=list(dv_w.values()))[0]
        _, ten_dv, modality, tat_chuan = dv_by_ma[ma_dv]
        # TAT CĐHA đo từ CHỈ ĐỊNH (khác XN — xem radiology_kpis/repository.py),
        # rút quanh chuẩn của chính dịch vụ đó.
        tat_phut = tat_quanh_chuan(rng, tat_chuan)
        thuc_hien = chi_dinh + timedelta(minutes=max(5, int(tat_phut * rng.uniform(0.3, 0.7))))
        tra = chi_dinh + timedelta(minutes=tat_phut)
        if thuc_hien > ANCHOR_NOW:
            thuc_hien = None
        if tra > ANCHOR_NOW:
            tra = None
        xong = tra is not None
        ngay = chi_dinh.date()
        cdha.append({
            "id_cdha": id_cd, "ma_benh_nhan": ma_bn,
            "ma_dv_cdha": ma_dv, "ma_modality": modality,
            "ma_bs_doc": rng.choice(bs_doc), "ma_khoa_cd": khoa,
            "ma_trang_thai": ("TT_HA_KQ" if xong else "TT_HA_TH" if thuc_hien else "TT_HA_CD"),
            "date_key_chi_dinh": dkey(ngay),
            "date_key_tra_kq": dkey(tra.date()) if xong else "",
            "ma_phieu_cd": f"PCD{ngay.strftime('%Y%m%d')}{id_cd:04d}",
            "accession_number": f"ACC{ngay.strftime('%Y%m%d')}{id_cd:05d}",
            "t_chi_dinh": iso(chi_dinh), "t_thuc_hien": iso(thuc_hien),
            "t_tra_kq": iso(tra),
            "tat_phut": int((tra - chi_dinh).total_seconds() // 60) if tra else "",
        })
        id_cd += 1

    # (a) ngoại trú — 32% lượt có chỉ định CLS được chụp thêm
    for v in kcb_rows:
        if v["time_chi_dinh_cls"] and rng.random() < 0.32:
            them_cdha(v["benh_nhan_ma"], v["ma_phong_ban"],
                      datetime.fromisoformat(v["time_chi_dinh_cls"])
                      + timedelta(minutes=rng.randint(5, 40)))

    # (b) nội trú — mỗi lượt 0–3 ca, rải trong thời gian nằm viện
    for s in dieu_tri:
        vao = datetime.fromisoformat(s["time_nhap_vien_dt"])
        ra = datetime.fromisoformat(s["time_ra_vien"]) if s["time_ra_vien"] else ANCHOR_NOW
        het = min(ra, ANCHOR_NOW)
        if het <= vao:
            continue
        for _ in range(rng.choices([0, 1, 2, 3], weights=[22, 45, 24, 9])[0]):
            phut = rng.randint(0, max(1, int((het - vao).total_seconds() // 60)))
            chi_dinh = vao + timedelta(minutes=phut)
            # Chụp trong giờ hành chính, trừ ca cấp cứu ban đêm (10%).
            if not (7 <= chi_dinh.hour <= 18) and rng.random() > 0.10:
                chi_dinh = chi_dinh.replace(hour=rng.randint(8, 16), minute=rng.randint(0, 59))
                if chi_dinh > het:
                    continue
            them_cdha(s["ma_benh_nhan"], s["ma_phong_ban"], chi_dinh)


    # Bảo đảm NGÀY NEO có ít nhất 3 ca nguy kịch. Để ngẫu nhiên thì bảng
    # /lab/critical-values rỗng đúng vào ngày đang xem (đã xảy ra ở bản seed đầu:
    # 5 ca nguy kịch rơi hết vào 25/07, 24/07, 20/07, 14/07).
    ung_vien = [r for r in ket_qua
                if r["t_tra_kq"] and datetime.fromisoformat(r["t_tra_kq"]).date() == ANCHOR
                and r["ma_xn"] in crit_by_ma and r["ma_xn"] not in XN_DINH_TINH]
    dang_co = [r for r in ung_vien if r["is_critical"] == "true"]
    for r in ung_vien[: max(0, 3 - len(dang_co))]:
        _, c_lo, c_hi, _ = crit_by_ma[r["ma_xn"]]
        # Vượt ngưỡng nào có ngưỡng đó; ưu tiên ngưỡng TRÊN cho dễ đọc.
        r["gia_tri_so"] = (round(c_hi * rng.uniform(1.05, 1.35), 2) if c_hi is not None
                           else round(c_lo * rng.uniform(0.6, 0.9), 2))
        r["is_critical"], r["is_abnormal"] = b(True), b(True)

    # PACS: 10 ngày × 24 khung giờ. Tăng theo NHỊP NGÀY/ĐÊM — giờ hành chính máy
    # chụp chạy liên tục, đêm gần như phẳng. Rút cùng một khoảng cho cả 24 giờ
    # (bản seed đầu) thì đường dung lượng là một đoạn thẳng, không ai tin.
    pacs, tong = [], 20000.0
    da_dung = 12400.0
    for off in range(9, -1, -1):
        d = ANCHOR - timedelta(days=off)
        cuoi_tuan = d.weekday() >= 5
        for h in range(24):
            if 7 <= h <= 17:
                them = rng.uniform(3.0, 8.0) * (0.45 if cuoi_tuan else 1.0)
            elif 18 <= h <= 22:
                them = rng.uniform(1.0, 3.0) * (0.6 if cuoi_tuan else 1.0)
            else:
                them = rng.uniform(0.1, 0.8)
            da_dung += them
            pacs.append({
                "date_key": dkey(d), "time_key": h * 100,
                "dung_luong_da_dung_gb": round(da_dung, 2),
                "tong_dung_luong_gb": tong,
                "ty_le_su_dung": round(da_dung / tong * 100, 2),
            })
    return ket_qua, cdha, pacs


# ── FACT M04: phẫu thuật ──────────────────────────────────────────────────────
def gen_phau_thuat(rng, dims) -> list[dict]:
    """250 ca / 14 ngày. Hôm nay chừa vài ca ĐANG MỔ (time_ket_thuc NULL).

    Tai biến/tử vong dùng mã 0 = "Không" nên hầu hết ca mang giá trị 0 — tỷ lệ
    thật phải đếm `<> 0`. Giữ tỷ lệ hợp lý (~4% tai biến, ~0.8% tử vong).
    """
    pt = [n["ma_nhan_vien"] for n in dims["dim_nhan_vien"] if n["vai_tro"] == "BS phẫu thuật"]
    gm = [n["ma_nhan_vien"] for n in dims["dim_nhan_vien"] if n["vai_tro"] == "BS gây mê"]
    dd = [n["ma_nhan_vien"] for n in dims["dim_nhan_vien"] if n["vai_tro"] == "Điều dưỡng"]
    ktv = [n["ma_nhan_vien"] for n in dims["dim_nhan_vien"] if n["vai_tro"] == "KTV"]
    bn = dims["dim_benh_nhan"]
    phong = [m for m, _ in PHONG_MO]

    rows = []
    for off in range(KCB_DAYS - 1, -1, -1):
        d = ANCHOR - timedelta(days=off)
        # Mổ phiên gần như không chạy cuối tuần → dáng ngày còn dốc hơn khám.
        n_day = 20 if off == 0 else so_ca_ngay(rng, 21, d, off)
        for i in range(n_day):
            ma_dv, ten_dv, chuan = rng.choice(DICH_VU_PT)
            p = rng.choice(bn)
            # 4 ca cuối của hôm nay để ĐANG MỔ — phòng mổ ở trạng thái 3. Ca đang
            # mổ phải bắt đầu NGAY TRƯỚC "bây giờ", nếu không thời lượng ca hiện
            # ra vài chục tiếng.
            dang_mo = off == 0 and i >= n_day - 4
            keo_dai = timedelta(minutes=max(15, int(rng.gauss(chuan, chuan * 0.25))))
            if dang_mo:
                bat_dau = ANCHOR_NOW - timedelta(minutes=rng.randint(20, 150))
            elif off == 0:
                bat_dau = ANCHOR_NOW - keo_dai - timedelta(minutes=rng.randint(15, 260))
            else:
                bat_dau = at(d, rng.randint(7, 17), rng.choice([0, 15, 30, 45]))
            ket_thuc = None if dang_mo else bat_dau + keo_dai
            tai_bien = rng.choices([0, 1, 2, 3], weights=[96, 2, 1, 1])[0]
            tu_vong = 0 if tai_bien == 0 else rng.choices([0, 1, 2], weights=[92, 4, 4])[0]
            rows.append({
                "ca_phau_thuat_id": f"PT{d.strftime('%Y%m%d')}-{i + 1:03d}",
                "benh_nhan_ma": p["ma_benh_nhan"], "benh_nhan_ten": p["ten_benh_nhan"],
                "ma_phong_ban": rng.choice(NON_EMERGENCY),
                "ma_phong_mo": rng.choice(phong),
                "ma_dich_vu": ma_dv, "ten_dich_vu": ten_dv,
                "phuong_phap_pttt": rng.choice(PP_PTTT),
                "phuong_phap_vo_cam": rng.choice(PP_VO_CAM),
                "time_bat_dau_phau_thuat": iso(bat_dau),
                "time_ket_thuc_phau_thuat": iso(ket_thuc),
                "time_tieu_chuan_phau_thuat": chuan,
                "ma_trang_thai_phong_mo": TT_DANG_MO if dang_mo else rng.choice([TT_VE_SINH, TT_SAN_SANG]),
                "bac_si_pt": rng.choice(pt), "phu_mo_1": rng.choice(pt),
                "phu_mo_2": rng.choice(ktv), "bac_si_gay_me": rng.choice(gm),
                "phu_me_1": rng.choice(dd), "phu_me_2": rng.choice(dd),
                "dieu_duong": rng.choice(dd),
                "ma_tt_tai_bien": tai_bien, "ma_tinh_trang_tv": tu_vong,
                "ngay_key": dkey(d),
            })
    return rows


# ── FACT M04: vật tư dùng theo ca mổ ──────────────────────────────────────────
def gen_vat_tu_phau_thuat(rng, ca_mo) -> list[dict]:
    """5–8 dòng vật tư cho mỗi ca mổ — bộ chung + theo phương pháp + theo dịch vụ.

    KHÔNG rải ngẫu nhiên từ cả danh mục: vật tư một ca mổ là hệ quả của cách mổ.
    Ca nội soi phải có bộ nội soi + trocar, ca thay van tim phải có van — bốc bừa
    thì ra ca mổ mở dùng trocar, nhìn là biết dữ liệu bịa.

    Mỗi vật tư CHỈ MỘT DÒNG trong ca (dùng ở nhiều bước thì cộng dồn số lượng),
    đúng grain đã khai ở silver — nên gom vào dict theo mã trước khi đổ ra dòng.

    Ca ĐANG MỔ (`time_ket_thuc_phau_thuat` NULL) vẫn có vật tư: kiểm kê ghi ngay
    lúc mở bộ dụng cụ chứ không đợi đóng ca — widget "kiểm kê tự động" nhìn được
    ca đang chạy là nhờ vậy.
    """
    rows = []
    for ca in ca_mo:
        can = list(VT_CHUNG)
        pp = ca["phuong_phap_pttt"]
        can += VT_THEO_PP["noi_soi" if "Nội soi" in pp else "mo_mo"]
        can += VT_THEO_DV.get(ca["ma_dich_vu"], [])
        # Có tai biến ⇒ hút dịch + gạc thêm; đây là dấu vết duy nhất của tai biến
        # trong bảng vật tư, để đối chiếu chéo được với ma_tt_tai_bien bên fact cha.
        if ca["ma_tt_tai_bien"] != 0:
            can += [("VT010", 1, 2), ("VT002", 5, 10)]
        if rng.random() < 0.3:
            can.append(("VT011", 1, 1))         # dẫn lưu — không phải ca nào cũng đặt

        gom: dict[str, int] = {}
        for ma, lo, hi in can:
            gom[ma] = gom.get(ma, 0) + rng.randint(lo, hi)
        for i, (ma, sl) in enumerate(gom.items(), start=1):
            rows.append({
                "vat_tu_ca_mo_id": f"{ca['ca_phau_thuat_id']}-{i:02d}",
                "ca_phau_thuat_id": ca["ca_phau_thuat_id"],
                "ma_vat_tu": ma, "ten_vat_tu": VT_TEN[ma],
                "so_luong": sl, "dvt_ma": VT_DVT[ma],
            })
    return rows


# ── Thứ tự cột của từng CSV (= cột khai trong silver.TABLE_SPECS) ─────────────
# `fact_pacs_storage.snapshot_key` KHÔNG có ở đây: khoá ghép, ingest tự dựng từ
# (date_key, time_key) — gửi lên sẽ lệch sau khi tịnh tiến ngày.
COLUMNS: dict[str, list[str]] = {
    "dim_phong_ban": ["ma_phong_ban", "ten_phong_ban", "loai_phong_ban", "so_giuong"],
    "dim_benh_nhan": ["ma_benh_nhan", "ten_benh_nhan", "gioi_tinh", "ngay_sinh",
                      "dia_chi", "so_dien_thoai", "so_bhyt"],
    "dim_nhan_vien": ["ma_nhan_vien", "ten_nhan_vien", "vai_tro", "khoa", "ma_khoa", "gioi_tinh"],
    "dim_trang_thai_xn": ["trang_thai_xn_id", "trang_thai_xn_desc"],
    "dim_tt_thanh_toan": ["ma_tt_thanh_toan", "ma_thanh_toan_decs"],
    "dim_trang_thai_kham": ["trang_thai_kham_id", "trang_thai_kham_desc"],
    "dim_giuong_benh": ["ma_giuong_benh", "ma_buong", "loai_giuong", "is_su_dung"],
    "dim_date": ["ngay_key", "ngay_day_du", "ngay", "thang", "quy", "nam",
                 "thu_trong_tuan", "is_cuoi_tuan", "is_ngay_le"],
    "dim_loai_su_kien_giuong": ["loai_su_kien_giuong_id", "ten_loai_su_kien_giuong"],
    "dim_trang_thai_dt": ["trang_thai_dt_id", "ten_trang_thai_dt"],
    "dim_nhom_xn": ["ma_nhom_xn", "ten_nhom_xn", "tat_tieu_chuan_phut"],
    "dim_xet_nghiem": ["ma_dv_xn", "ten_xn", "ma_nhom_xn", "don_vi", "ref_low", "ref_high"],
    "dim_nguong_critical": ["ma_xn", "critical_low", "critical_high", "don_vi"],
    "dim_nhom_dv_cdha": ["ma_nhom_dv_cdha", "ten_nhom_dv_cdha"],
    "dim_dich_vu_cdha": ["ma_dv_cdha", "ten_dv_cdha", "ma_modality", "tat_tieu_chuan_phut"],
    "dim_trang_thai_cls": ["ma_trang_thai", "ten_trang_thai", "loai"],
    "dim_time": ["time_key", "gio", "phut", "khung_gio"],
    "dim_phong_mo": ["ma_phong_mo", "ten_phong_mo"],
    "dim_dich_vu": ["ma_dv_phau_thuat", "ten_dv_phau_thuat", "time_tieu_chuan_phau_thuat"],
    "dim_trang_thai_phong_mo": ["ma_trang_thai_phong_mo", "ten_trang_thai_phong_mo"],
    "dim_dvt": ["dvt_ma", "dvt_ten"],
    "dim_vat_tu": ["ma_vat_tu", "ten_vat_tu", "nhom_vat_tu", "dvt_ma"],
    "dim_tai_bien": ["ma_tt_tai_bien", "mo_ta_tt_tai_bien"],
    "dim_tu_vong": ["ma_tinh_trang_tv", "mo_ta_tinh_trang_tv"],
    "fact_kham_chua_benh": [
        "so_kham_benh_id", "benh_nhan_ma", "benh_nhan_ten", "ma_nhan_vien",
        "ma_phong_ban", "trang_thai_kham_id", "trang_thai_xn_id", "ma_tt_thanh_toan",
        "trang_thai_ylenh_thuoc", "is_ca_cap_cuu", "is_phan_cong_KCB",
        "trang_thai_nhap_vien", "time_dang_ky_kham", "time_bat_dau_kham",
        "time_chi_dinh_cls", "time_lay_mau", "time_chay_may_xn", "time_tra_ket_qua_xn",
        "time_ra_ylenh", "time_thanh_toan", "time_xuat_thuoc", "time_hoan_thanh"],
    "fact_dieu_tri": ["luot_dieu_tri_id", "ma_benh_nhan", "ma_phong_ban", "ma_bac_si_dt",
                      "ma_giuong_benh", "time_nhap_vien_dt", "trang_thai", "time_ra_vien",
                      "so_ngay_dt", "is_nguy_kich"],
    "fact_giuong_thay_doi": ["thay_doi_giuong_id", "luot_dieu_tri_id", "ma_benh_nhan",
                             "loai_su_kien_giuong_id", "ma_phong_ban", "ma_giuong_benh",
                             "time_bat_dau_nam", "time_ket_thuc_nam", "so_ngay_dt", "reason"],
    "fact_giuong_hang_ngay_snapshot": ["snapshot_key", "ngay_key", "ma_giuong_benh_key",
                                       "ma_phong_ban", "da_su_dung_flag", "ma_benh_nhan_key",
                                       "luot_dieu_tri_id", "so_gio_su_dung"],
    "fact_ket_qua_xn": ["id_kq_xn", "ma_benh_nhan", "ma_xn", "ma_bs_dieu_tri", "ma_khoa_cd",
                        "ma_trang_thai_cls", "date_key_chi_dinh", "date_key_tra_kq",
                        "ma_mau", "ma_phieu_cd", "gia_tri_so", "gia_tri_text", "don_vi",
                        "ref_low", "ref_high", "critical_low", "critical_high",
                        "is_critical", "is_abnormal", "t_chi_dinh", "t_lay_mau",
                        "t_thuc_hien", "t_tra_kq", "tat_phut"],
    "fact_cdha": ["id_cdha", "ma_benh_nhan", "ma_dv_cdha", "ma_modality", "ma_bs_doc",
                  "ma_khoa_cd", "ma_trang_thai", "date_key_chi_dinh", "date_key_tra_kq",
                  "ma_phieu_cd", "accession_number", "t_chi_dinh", "t_thuc_hien",
                  "t_tra_kq", "tat_phut"],
    "fact_pacs_storage": ["date_key", "time_key", "dung_luong_da_dung_gb",
                          "tong_dung_luong_gb", "ty_le_su_dung"],
    "fact_phau_thuat": [
        "ca_phau_thuat_id", "benh_nhan_ma", "benh_nhan_ten", "ma_phong_ban", "ma_phong_mo",
        "ma_dich_vu", "ten_dich_vu", "phuong_phap_pttt", "phuong_phap_vo_cam",
        "time_bat_dau_phau_thuat", "time_ket_thuc_phau_thuat", "time_tieu_chuan_phau_thuat",
        "ma_trang_thai_phong_mo", "bac_si_pt", "phu_mo_1", "phu_mo_2", "bac_si_gay_me",
        "phu_me_1", "phu_me_2", "dieu_duong", "ma_tt_tai_bien", "ma_tinh_trang_tv", "ngay_key"],
    # Không có cột ngày — ngày lấy qua join ca_phau_thuat_id (xem silver.TABLE_SPECS).
    "fact_vat_tu_phau_thuat": ["vat_tu_ca_mo_id", "ca_phau_thuat_id", "ma_vat_tu",
                               "ten_vat_tu", "so_luong", "dvt_ma"],
}


def build(seed: int) -> dict[str, list[dict]]:
    rng = random.Random(seed)
    tables = gen_dims(rng)
    dim_giuong, dieu_tri, su_kien, snapshots = gen_noi_tru(rng, tables)
    tables["dim_giuong_benh"] = dim_giuong
    tables["fact_kham_chua_benh"] = gen_kcb(rng, tables)
    tables["fact_dieu_tri"] = dieu_tri
    tables["fact_giuong_thay_doi"] = su_kien
    tables["fact_giuong_hang_ngay_snapshot"] = snapshots
    # CLS sinh TỪ lượt khám + lượt nội trú nên phải nhận hai bảng đó, không tự
    # bịa bệnh nhân/khoa/bác sĩ riêng.
    kq_xn, cdha, pacs = gen_cls(rng, tables, tables["fact_kham_chua_benh"], dieu_tri)
    tables["fact_ket_qua_xn"] = kq_xn
    tables["fact_cdha"] = cdha
    tables["fact_pacs_storage"] = pacs
    tables["fact_phau_thuat"] = gen_phau_thuat(rng, tables)
    # Vật tư sinh SAU và TỪ ca mổ (cùng lý do CLS sinh từ lượt khám): vật tư phải
    # khớp phương pháp mổ + dịch vụ của đúng ca đó. Đặt cuối build() còn để mọi
    # bảng cũ giữ nguyên chuỗi rng — cùng --seed vẫn ra đúng byte CSV đã commit.
    tables["fact_vat_tu_phau_thuat"] = gen_vat_tu_phau_thuat(rng, tables["fact_phau_thuat"])
    return tables


def check_against_silver() -> list[str]:
    """Đối chiếu COLUMNS với silver.TABLE_SPECS — chỉ chạy được nơi có pyarrow."""
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from app.modules.ingest.silver import TABLE_SPECS

    problems = []
    for t, spec in TABLE_SPECS.items():
        want = [c for c, _, _ in spec["cols"]]
        if spec.get("key_parts"):
            want = [c for c in want if c != spec["key"]]   # khoá ghép do ingest tự dựng
        got = COLUMNS.get(t)
        if got is None:
            problems.append(f"{t}: thiếu trong COLUMNS")
        elif got != want:
            problems.append(f"{t}: lệch cột\n    silver: {want}\n    seed  : {got}")
    for t in COLUMNS:
        if t not in TABLE_SPECS:
            problems.append(f"{t}: có trong COLUMNS nhưng silver không khai")
    return problems


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(Path(__file__).resolve().parents[1] / "seed"),
                    help="thư mục ghi CSV (mặc định hdos-serving/seed)")
    ap.add_argument("--seed", type=int, default=20260727, help="hạt giống rng")
    ap.add_argument("--check", action="store_true",
                    help="đối chiếu header với silver.TABLE_SPECS rồi thoát")
    args = ap.parse_args()

    if args.check:
        problems = check_against_silver()
        for p in problems:
            print("  ✗", p)
        print("OK — 33 bảng khớp cột với silver." if not problems
              else f"{len(problems)} bảng lệch.")
        return 1 if problems else 0

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    tables = build(args.seed)

    missing = set(COLUMNS) - set(tables)
    if missing:
        raise SystemExit(f"Chưa sinh dữ liệu cho: {sorted(missing)}")

    tong = 0
    for table in COLUMNS:                       # ghi theo thứ tự khai, cho ổn định
        cols = COLUMNS[table]
        rows = tables[table]
        for i, r in enumerate(rows):            # bắt lệch cột NGAY khi sinh
            if set(r) != set(cols):
                raise SystemExit(
                    f"{table} dòng {i}: cột lệch\n  thừa: {sorted(set(r) - set(cols))}"
                    f"\n  thiếu: {sorted(set(cols) - set(r))}")
        path = out / f"{table}.csv"
        with path.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cols, extrasaction="raise")
            w.writeheader()
            w.writerows(rows)
        tong += len(rows)
        print(f"  {table:38s} {len(rows):5d} dòng")
    print(f"\nĐã ghi {len(COLUMNS)} file CSV vào {out} — tổng {tong} dòng "
          f"(ngày neo {ANCHOR.isoformat()}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
