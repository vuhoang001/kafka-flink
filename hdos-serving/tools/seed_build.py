#!/usr/bin/env python3
"""Sinh BỘ SEED CỐ ĐỊNH ra `seed/*.csv` — 56 bảng (39 dim + 17 fact) của M01→M04, M06, M07, M10.

Chạy MỘT LẦN rồi commit CSV; từ đó CSV mới là nguồn sự thật, sửa tay trực tiếp
được. Muốn dựng lại bộ khác thì đổi tham số và chạy lại — cùng `--seed` luôn ra
đúng byte cũ (rng tất định, không dùng datetime.now()).

    python tools/seed_build.py                 # ghi vào seed/
    python tools/seed_build.py --out /tmp/x    # thử ra chỗ khác
    python tools/seed_build.py --check         # đối chiếu header với TABLE_SPECS

QUY ƯỚC — ba điều quyết định cách đọc file này:

1. NGÀY NEO CỐ ĐỊNH `ANCHOR` (2026-07-27). Mọi mốc thời gian nằm trong
   [ANCHOR-29, ANCHOR]. Lúc nạp, `seed_reset.py` TỊNH TIẾN toàn bộ sao cho
   ANCHOR = hôm nay, nên màn hình lọc `current_date` luôn có dữ liệu dù reset
   sau bao lâu. Vì thế ở đây cứ viết ngày tuyệt đối cho dễ đọc.

1b. CHỈ GHI NHẬN CÁI ĐÃ XẢY RA — `ANCHOR_NOW` (ANCHOR 12:00) LÀ "BÂY GIỜ".
   Mốc GHI NHẬN SỰ KIỆN (lấy mẫu, trả kết quả, ra viện, hoàn thành lượt khám…)
   KHÔNG ĐƯỢC vượt `ANCHOR_NOW`, và trạng thái đi kèm phải tụt về đúng bậc cuối
   cùng thật sự đạt được. Mốc KẾ HOẠCH / HẠN CHÓT / HIỆU LỰC (`time_deadline_xu_ly`,
   `hieu_luc_tu`, `hieu_luc_den`, `ngay_het_han`) thì ĐƯỢC phép ở tương lai — đó
   là bản chất của chúng.

   Vì sao thành một quy ước riêng: quy ước 1 chỉ nói tới NGÀY, nên mốc rơi vào
   buổi chiều ngày neo vẫn "hợp lệ" mà thực chất là chuyện chưa xảy ra. Bộ sinh
   ca mổ đã theo luật này từ đầu (`_xep_ca_mo`), nhánh cận lâm sàng thì không —
   và hậu quả đo được trên .60 ngày 04/08/2026: phễu "Trạng thái mẫu" báo 61 mẫu
   đã trả kết quả trong khi thực tế 51, vì 10 mẫu Vi sinh mang trạng thái
   `TT_XN_KQ` kèm giá trị 'Âm tính' mà giờ trả kết quả còn cách 29 tiếng.
   `seed_check.py` nay kiểm bất biến này trên toàn bộ 56 bảng.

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

# ── KHOA SUY TỪ HỒ SƠ BỆNH NHÂN, không bốc ngẫu nhiên ────────────────────────
# Bản trước bốc khoa bằng `rng.choice`, nên bộ seed có bé 4 tuổi nằm Nội tổng hợp,
# cụ ông 72 tuổi khám ở Nhi khoa, bệnh nhân NAM nằm khoa Sản và một ca "mổ lấy
# thai" cho bé trai 9 tuổi. Mọi khoá ngoại vẫn hợp lệ nên bộ kiểm cũ không bắt
# được — nhưng mở màn hình ra là thấy sai ngay, và đó chính là loại lỗi làm người
# dùng mất niềm tin vào cả con số đúng nằm bên cạnh.
#
# Từ đây khoa là HỆ QUẢ của tuổi + giới, và ba luật dưới là luật DUY NHẤT quyết
# định chuyện đó — sửa kịch bản hay sửa dân số thì vẫn phải đi qua chúng.
TUOI_NHI = 16                    # dưới 16 tuổi ⇒ khoa Nhi
TUOI_SINH_DE = (15, 50)          # khoảng tuổi được vào khoa Sản
KHOA_NHI, KHOA_SAN, KHOA_KHAM, KHOA_TIM_MACH = "PB003", "PB002", "PB006", "PB005"
KHOA_NOI_TRU_NGUOI_LON = ["PB004", "PB005", "PB007"]


def tuoi_bn(p: dict, moc: date | None = None) -> int:
    moc = moc or ANCHOR
    s = date.fromisoformat(p["ngay_sinh"])
    return moc.year - s.year - ((moc.month, moc.day) < (s.month, s.day))


def la_tre_em(p: dict) -> bool:
    return tuoi_bn(p) < TUOI_NHI


def la_san_phu(p: dict) -> bool:
    """Có thể nằm khoa Sản / mang chẩn đoán sản khoa / mổ lấy thai."""
    return p["gioi_tinh"] == "Nữ" and TUOI_SINH_DE[0] <= tuoi_bn(p) <= TUOI_SINH_DE[1]


def khoa_noi_tru_hop_le(p: dict, cap_cuu: bool = False) -> list[str]:
    """Các khoa NỘI TRÚ nhận được bệnh nhân này."""
    if la_tre_em(p):
        return [KHOA_NHI]
    ds = list(KHOA_NOI_TRU_NGUOI_LON)
    if la_san_phu(p):
        ds.append(KHOA_SAN)
    if cap_cuu:
        ds.append(EMERGENCY_DEPT)
    return ds


def khoa_kham_hop_le(p: dict) -> list[str]:
    """Các khoa khám được cho bệnh nhân này (ngoại trú, không phải ca cấp cứu)."""
    if la_tre_em(p):
        return [KHOA_NHI]
    ds = [KHOA_KHAM, KHOA_TIM_MACH]
    if la_san_phu(p):
        ds.append(KHOA_SAN)
    return ds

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
DICH_VU_PT_MAP = {ma: (ten, chuan) for ma, ten, chuan in DICH_VU_PT}
# Ca mổ nào thuộc khoa nào — bốc ngẫu nhiên trong 8 dịch vụ thì ra "thay van tim ở
# khoa Nhi" và "khoa Sản mổ thoát vị bẹn". Mổ lấy thai CHỈ có ở khoa Sản, mà khoa
# Sản chỉ nhận sản phụ, nên chuyện "mổ lấy thai cho bệnh nhân nam" hết đường xảy ra.
PT_THEO_KHOA = {
    "PB001": ["DV_PT05", "DV_PT06", "DV_PT08"],            # Cấp cứu: mổ cấp cứu
    "PB002": ["DV_PT03"],                                  # Sản: mổ lấy thai
    "PB003": ["DV_PT05", "DV_PT06"],                       # Nhi: ruột thừa, kết hợp xương
    "PB004": ["DV_PT07", "DV_PT01"],                       # Ung bướu: u giáp, nội soi tiêu hoá
    "PB005": ["DV_PT04", "DV_PT02"],                       # Tim mạch: van tim, nội soi lồng ngực
    "PB007": ["DV_PT01", "DV_PT05", "DV_PT08"],            # Nội tổng hợp: ngoại chung
}
TRANG_THAI_PHONG_MO = [(1, "Vệ sinh"), (2, "Sẵn sàng"), (3, "Đang mổ")]
TT_VE_SINH, TT_SAN_SANG, TT_DANG_MO = 1, 2, 3
DVT = [("DVT01", "Cái"), ("DVT02", "Bộ"), ("DVT03", "Chiếc")]
# Mã 0 = "Không" ⇒ MỌI ca đều có giá trị; tỷ lệ tai biến phải đếm `<> 0`.
TAI_BIEN = [(0, "Không"), (1, "Tai biến do phẫu thuật"),
            (2, "Tai biến do gây mê"), (3, "Tai biến do thủ thuật")]
TU_VONG = [(0, "Không"), (1, "Tử vong trên bàn mổ"), (2, "Tử vong sau 24 giờ")]
PP_PTTT = ["Nội soi", "Mổ mở", "Nội soi hỗ trợ", "Vi phẫu"]
PP_VO_CAM = ["Gây mê nội khí quản", "Gây tê tủy sống", "Gây tê tại chỗ", "Gây mê tĩnh mạch"]
# Phương pháp mổ và vô cảm ĐI THEO DỊCH VỤ. Bốc ngẫu nhiên thì ra "mổ lấy thai
# bằng vi phẫu" và "thay van tim gây tê tại chỗ" — và tệ hơn: `gen_vat_tu` đọc
# `phuong_phap_pttt` để cấp vật tư, nên một ca mổ mở bốc trúng "Nội soi" sẽ tiêu
# hao trocar mà không có dao mổ. Liệt kê nhiều lựa chọn cho mỗi dịch vụ để cả 4
# giá trị của PP_PTTT vẫn còn mặt trong bộ seed.
PP_THEO_DICH_VU = {
    "DV_PT01": ["Nội soi", "Nội soi hỗ trợ"],
    "DV_PT02": ["Nội soi"],
    "DV_PT03": ["Mổ mở"],
    "DV_PT04": ["Mổ mở"],
    "DV_PT05": ["Nội soi"],
    "DV_PT06": ["Mổ mở"],
    "DV_PT07": ["Mổ mở", "Vi phẫu"],
    "DV_PT08": ["Mổ mở", "Nội soi hỗ trợ"],
}
VO_CAM_THEO_DICH_VU = {
    "DV_PT01": ["Gây mê nội khí quản", "Gây mê tĩnh mạch"],
    "DV_PT02": ["Gây mê nội khí quản"],
    "DV_PT03": ["Gây tê tủy sống"],
    "DV_PT04": ["Gây mê nội khí quản"],
    "DV_PT05": ["Gây mê nội khí quản", "Gây mê tĩnh mạch"],
    "DV_PT06": ["Gây tê tủy sống", "Gây mê nội khí quản"],
    "DV_PT07": ["Gây mê nội khí quản"],
    "DV_PT08": ["Gây tê tủy sống", "Gây tê tại chỗ"],
}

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
    #
    # CƠ CẤU TUỔI ĐẶT THEO KHỐI, không bốc đều 1–88. `gen_population` gán kịch bản
    # theo THỨ TỰ: 24 người đầu là khối NGOẠI TRÚ, 26 người sau là khối NỘI TRÚ.
    # Mà bệnh nhi nội trú chỉ nằm được ở khoa Nhi — 8 giường. Bốc tuổi đều thì có
    # lần ra 9–10 bệnh nhi nội trú và không còn giường đúng chuyên khoa để xếp;
    # cố định 4 bệnh nhi mỗi khối vừa dưới trần đó, vừa đủ để khoa Nhi luôn có ca
    # ngoại trú lẫn nội trú thay vì trống trơn.
    tre_em, nguoi_lon, cao_tuoi = (2, TUOI_NHI - 1), (TUOI_NHI, 64), (65, 88)
    khoi_tuoi = [[tre_em] * 4 + [nguoi_lon] * 14 + [cao_tuoi] * 6,    # 24 ngoại trú
                 [tre_em] * 4 + [nguoi_lon] * 16 + [cao_tuoi] * 6]    # 26 nội trú
    for k in khoi_tuoi:
        rng.shuffle(k)
    ke_hoach_tuoi = khoi_tuoi[0] + khoi_tuoi[1]
    benh_nhan = []
    for i in range(1, 51):
        nam = rng.random() < 0.48
        tuoi = rng.randint(*ke_hoach_tuoi[i - 1])
        # Lùi thêm một năm nếu sinh nhật CHƯA tới trong năm neo, để tuổi tính ở
        # ngày neo đúng bằng `tuoi`. Không lùi thì người "16 tuổi" hoá 15 và bị
        # xếp thành bệnh nhi — đúng thứ làm vỡ trần 8 giường của khoa Nhi.
        thang, ngay_sinh = rng.randint(1, 12), rng.randint(1, 28)
        sinh = date(ANCHOR.year - tuoi - ((thang, ngay_sinh) > (ANCHOR.month, ANCHOR.day)),
                    thang, ngay_sinh)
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
    # 11 điều dưỡng (trước là 8): mỗi kíp mổ cần 3 người RỜI NHAU (phụ mê 1 · 2 +
    # điều dưỡng dụng cụ), nên 8 người chỉ đủ 2 kíp chạy song song — không đủ để
    # xếp hết số ca mổ của ngày neo và ca tử vong bị đẩy sang hôm trước, làm card
    # "Tử vong" của M04 rỗng. Bù lại từ nhóm BS điều trị (20 → 17, mỗi khoa vẫn
    # còn ít nhất 2 người) để giữ nguyên 50 nhân sự lâm sàng.
    vai_tro_plan = (["BS điều trị"] * 17 + ["BS phẫu thuật"] * 8 + ["BS gây mê"] * 5
                    + ["BS đọc"] * 4 + ["KTV"] * 5 + ["Điều dưỡng"] * 11)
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
    # 6 nhân sự TÀI CHÍNH (NV051..NV056) — người thu ngân và giám định BHYT của
    # M06. Không có họ thì `fact_thu_ngan.ma_nhan_vien` phải để trống hoặc mượn
    # điều dưỡng, mà "điều dưỡng thu tiền viện phí" là dữ liệu sai nhìn thấy được.
    #
    # ⚠️ RNG RIÊNG, cố ý: dùng chung `rng` thì 6 lời gọi thêm vào đây xê dịch cả
    # chuỗi ngẫu nhiên phía sau và đổi trắng 40 file CSV của M01–M04 — xem
    # `NHAN_SU_TC_SEED`.
    rng_tc = random.Random(NHAN_SU_TC_SEED)
    for vt, n in NHAN_SU_TAI_CHINH:
        for _ in range(n):
            i = len(nhan_vien) + 1
            nam = rng_tc.random() < 0.4
            khoa = ma_khoa_list[i % len(ma_khoa_list)]
            nhan_vien.append({
                "ma_nhan_vien": f"NV{i:03d}",
                "ten_nhan_vien": ten_nguoi(rng_tc, nam),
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


# ── DANH MỤC KHO THUỐC & VTYT (M07) ──────────────────────────────────────────
#
# 50 mã: 35 thuốc + 12 VTYT + 3 hoá chất. Tên/hoạt chất/hàm lượng theo danh mục
# thật thường gặp ở bệnh viện tuyến tỉnh — KHÔNG sinh tên ngẫu nhiên: một danh
# mục dược mà tên thuốc là chuỗi bịa thì không ai soi ra được dữ liệu sai.
#
# ⚠️ 12 mã VTYT ở đây CHÍNH LÀ danh mục `dim_vat_tu` của M04 (xem `gen_dims`).
# Một bộ mã dùng cho cả hai bảng, đúng như docstring `DimVatTu` đã hẹn: "trùng mã
# với danh mục kho là chủ ý — khi M07 lên, `ma_vat_tu` là chỗ nối hai bên, không
# phải nối bằng tên". Trước 28/07/2026 hai bên dùng hai bộ mã rời (VT001… vs
# VT0401…) nên 0/15 mã khớp nhau và M04 ↔ M07 không join được dòng nào.

DUONG_DUNG = {
    "uong":    ("1.01", "Uống"),
    "tm":      ("1.02", "Tiêm tĩnh mạch"),
    "tb":      ("1.03", "Tiêm bắp"),
    "tdd":     ("1.04", "Tiêm dưới da"),
    "truyen":  ("1.05", "Truyền tĩnh mạch"),
    "khidung": ("1.09", "Khí dung"),
}

# (mã, tên, hoạt chất, hàm lượng, đường dùng, đơn vị tính, VEN)
# VEN là phân loại LÂM SÀNG — gán tay, không suy ra được từ giá. Ngược lại ABC
# suy được từ giá trị tiêu thụ nên để máy tính (xem `_xep_abc`).
THUOC = [
    ("T0001", "Paracetamol 500mg", "Paracetamol", "500mg", "uong", "Viên", "E"),
    ("T0002", "Paracetamol 1g/100ml", "Paracetamol", "1g/100ml", "truyen", "Chai", "E"),
    ("T0003", "Diclofenac 75mg/3ml", "Diclofenac", "75mg/3ml", "tb", "Ống", "E"),
    ("T0004", "Morphin 10mg/ml", "Morphin hydroclorid", "10mg/ml", "tm", "Ống", "V"),
    ("T0005", "Fentanyl 0,1mg/2ml", "Fentanyl", "0,1mg/2ml", "tm", "Ống", "V"),
    ("T0006", "Amoxicillin 500mg", "Amoxicillin", "500mg", "uong", "Viên", "E"),
    ("T0007", "Ceftriaxon 1g", "Ceftriaxon", "1g", "tm", "Lọ", "V"),
    ("T0008", "Cefazolin 1g", "Cefazolin", "1g", "tm", "Lọ", "E"),
    ("T0009", "Ceftazidim 1g", "Ceftazidim", "1g", "tm", "Lọ", "E"),
    ("T0010", "Meropenem 1g", "Meropenem", "1g", "tm", "Lọ", "V"),
    ("T0011", "Vancomycin 500mg", "Vancomycin", "500mg", "truyen", "Lọ", "V"),
    ("T0012", "Levofloxacin 500mg/100ml", "Levofloxacin", "500mg/100ml", "truyen", "Chai", "E"),
    ("T0013", "Metronidazol 500mg/100ml", "Metronidazol", "500mg/100ml", "truyen", "Chai", "E"),
    ("T0014", "Colistin 1 triệu UI", "Colistimethat natri", "1.000.000 UI", "truyen", "Lọ", "V"),
    ("T0015", "Natri clorid 0,9% 500ml", "Natri clorid", "0,9% 500ml", "truyen", "Chai", "V"),
    ("T0016", "Glucose 5% 500ml", "Glucose", "5% 500ml", "truyen", "Chai", "V"),
    ("T0017", "Ringer lactat 500ml", "Ringer lactat", "500ml", "truyen", "Chai", "V"),
    ("T0018", "Kali clorid 10% 10ml", "Kali clorid", "10% 10ml", "tm", "Ống", "V"),
    ("T0019", "Albumin 20% 50ml", "Albumin người", "20% 50ml", "truyen", "Lọ", "V"),
    ("T0020", "Adrenalin 1mg/ml", "Adrenalin", "1mg/ml", "tm", "Ống", "V"),
    ("T0021", "Noradrenalin 4mg/4ml", "Noradrenalin", "4mg/4ml", "truyen", "Ống", "V"),
    ("T0022", "Atropin sulfat 0,25mg/ml", "Atropin sulfat", "0,25mg/ml", "tm", "Ống", "V"),
    ("T0023", "Amiodaron 150mg/3ml", "Amiodaron", "150mg/3ml", "tm", "Ống", "V"),
    ("T0024", "Furosemid 20mg/2ml", "Furosemid", "20mg/2ml", "tm", "Ống", "V"),
    ("T0025", "Amlodipin 5mg", "Amlodipin", "5mg", "uong", "Viên", "E"),
    ("T0026", "Atorvastatin 20mg", "Atorvastatin", "20mg", "uong", "Viên", "E"),
    ("T0027", "Heparin 25.000UI/5ml", "Heparin natri", "25.000 UI/5ml", "tm", "Lọ", "V"),
    ("T0028", "Enoxaparin 40mg/0,4ml", "Enoxaparin natri", "40mg/0,4ml", "tdd", "Bơm tiêm", "V"),
    ("T0029", "Insulin glargin 100UI/ml", "Insulin glargin", "100 UI/ml", "tdd", "Bút tiêm", "V"),
    ("T0030", "Omeprazol 20mg", "Omeprazol", "20mg", "uong", "Viên", "E"),
    ("T0031", "Ondansetron 8mg/4ml", "Ondansetron", "8mg/4ml", "tm", "Ống", "E"),
    ("T0032", "Methylprednisolon 40mg", "Methylprednisolon", "40mg", "tm", "Lọ", "E"),
    ("T0033", "Salbutamol 5mg/2,5ml", "Salbutamol", "5mg/2,5ml", "khidung", "Ống", "V"),
    ("T0034", "Propofol 200mg/20ml", "Propofol", "200mg/20ml", "tm", "Ống", "V"),
    # Nhóm N — bổ trợ. Có mặt để cột "không thiết yếu" không rỗng: một màn hình
    # ABC-VEN mà nhóm N luôn trống thì không phân biệt được "đúng là không có"
    # với "truy vấn hỏng".
    ("T0035", "Vitamin 3B", "Vitamin B1 + B6 + B12", "100mg/200mg/200mcg", "uong", "Viên", "N"),
]

# (mã, tên, đơn vị tính, VEN, nhóm vật tư M04, mã ĐVT M04)
#
# `nhom_vat_tu` + `dvt_ma` là hai cột RIÊNG của `dim_vat_tu` (M04). Khai chung ở
# đây để một mặt hàng chỉ có MỘT dòng sự thật; `gen_dims` tách ra hai bảng.
# `dvt_ma` phải nằm trong danh mục đóng 3 mã của `dim_dvt` (Cái/Bộ/Chiếc).
VTYT = [
    ("VT0401", "Bơm tiêm 10ml", "Cái", "E", "Tiêu hao", "DVT01"),
    ("VT0402", "Kim luồn tĩnh mạch 20G", "Cái", "V", "Tiêu hao", "DVT01"),
    ("VT0403", "Dây truyền dịch", "Bộ", "V", "Tiêu hao", "DVT02"),
    ("VT0404", "Găng tay phẫu thuật vô khuẩn số 7", "Đôi", "E", "Tiêu hao", "DVT01"),
    ("VT0405", "Gạc phẫu thuật vô khuẩn", "Gói", "E", "Tiêu hao", "DVT01"),
    ("VT0406", "Săng mổ vô khuẩn", "Bộ", "E", "Tiêu hao", "DVT02"),
    ("VT0407", "Chỉ khâu Vicryl 3/0", "Sợi", "E", "Tiêu hao", "DVT03"),
    ("VT0408", "Dao mổ số 11", "Cái", "E", "Tiêu hao", "DVT03"),
    ("VT0409", "Ống nội khí quản số 7.5", "Cái", "V", "Tiêu hao", "DVT01"),
    ("VT0410", "Bộ dụng cụ nội soi ổ bụng", "Bộ", "E", "Dụng cụ", "DVT02"),
    ("VT0411", "Trocar nội soi", "Cái", "E", "Tiêu hao", "DVT01"),
    ("VT0412", "Lưới nhân tạo thoát vị", "Cái", "E", "Cấy ghép", "DVT01"),
]

HOA_CHAT = [
    ("HC0001", "Cồn 70 độ 500ml", "Chai", "E"),
    ("HC0002", "Povidon iod 10% 500ml", "Chai", "E"),
    ("HC0003", "Formalin 10% 1000ml", "Chai", "N"),
]

KHO = [("KHO01", "Kho Dược chính"), ("KHO02", "Kho lẻ nội trú"), ("KHO03", "Kho Vật tư y tế")]

NHOM_ABC = [
    ("A", "Nhóm thuốc/vật tư giá trị cao — chiếm ~70% tổng giá trị tiêu thụ"),
    ("B", "Nhóm thuốc/vật tư giá trị trung bình — chiếm ~20% tổng giá trị tiêu thụ"),
    ("C", "Nhóm thuốc/vật tư giá trị thấp — chiếm ~10% tổng giá trị tiêu thụ"),
]
NHOM_VEN = [
    ("V", "Nhóm thuốc sống còn/cấp cứu — dùng để cứu sống bệnh nhân hoặc bắt buộc "
          "phải có để duy trì dịch vụ y tế cơ bản"),
    ("E", "Nhóm thuốc/vật tư thiết yếu — điều trị các bệnh phổ biến nhưng không "
          "phải tình trạng cấp cứu đe dọa tính mạng ngay lập tức"),
    ("N", "Nhóm thuốc không thiết yếu — điều trị bệnh nhẹ, thuốc bổ, vitamin, hoặc "
          "thuốc chi phí cao mà hiệu quả không rõ rệt so với thuốc rẻ hơn"),
]

# Bậc giá gán theo ĐÚNG mặt hàng, không bốc ngẫu nhiên — bốc ngẫu nhiên từng sinh
# ra "Natri clorid 0,9% 500ml — 4.200.000đ/chai" (giá thật ~10.000đ): sai nằm ngay
# trên màn hình mà vẫn qua được mọi bất biến máy kiểm.
# Hàng RẺ vẫn có thể vào nhóm A — NaCl giá thấp nhưng dùng hàng chục nghìn
# chai/năm; đó là ABC đúng, không phải lỗi.
GIA_CAO = {"T0010", "T0011", "T0014", "T0019", "T0029"}
GIA_TRUNG = {"T0004", "T0005", "T0007", "T0009", "T0012", "T0013", "T0020", "T0021",
             "T0023", "T0027", "T0028", "T0032", "T0033", "T0034",
             "VT0402", "VT0403", "VT0409", "VT0410", "VT0411", "VT0412"}
BAC_GIA = {
    "cao":   ([180000, 250000, 480000, 850000, 2400000], [200, 300, 500, 800]),
    "trung": ([15000, 24000, 42000, 68000, 95000], [2000, 4000, 6000, 10000]),
    "thap":  ([300, 800, 1500, 3200, 7500], [20000, 35000, 50000, 80000]),
}

MUC_TRON = [5, 10, 20, 30, 50, 100, 150, 200, 300, 500, 1000, 2000, 5000]
# Số ngày chốt kho. >1 để câu "neo theo ngày chốt mới nhất" có cái để chọn — chỉ
# một ngày thì không phân biệt được truy vấn neo đúng với truy vấn quét cả bảng.
TON_KHO_DAYS = 3


def _tron(x: float) -> int:
    return next((m for m in MUC_TRON if m >= x), MUC_TRON[-1])


# ── DANH MỤC CHẤT LƯỢNG & AN TOÀN NGƯỜI BỆNH (M10) ───────────────────────────
#
# BỘ TIÊU CHÍ CHẤT LƯỢNG BỆNH VIỆN VIỆT NAM phiên bản 2.0, ban hành kèm Quyết
# định 6858/QĐ-BYT ngày 18/11/2016. CHÉP NGUYÊN VĂN 83 tiêu chí — không rút gọn,
# không sinh tên ngẫu nhiên: đây là văn bản pháp quy, bệnh viện đối chiếu từng mã
# khi tự đánh giá và khi báo cáo Sở Y tế. Một mã sai hay một tên bị cắt là bảng
# trên màn hình không khớp với biên bản giấy, và người dùng mất niềm tin vào cả
# màn hình chứ không riêng dòng đó.
#
# Cấu trúc 3 cấp: PHẦN (A–E) → CHƯƠNG (A1, C10…) → TIÊU CHÍ (A1.1, C10.2…).
# Số tiêu chí mỗi phần: A19 · B14 · C35 · D11 · E4 = 83.
BO_TIEU_CHI_VERSION = "2.0/QĐ6858-2016"
DIEM_TOI_DA = 5                      # thang điểm của bộ 2.0

PHAN_TIEU_CHI = [
    ("A", "PHẦN A. HƯỚNG ĐẾN NGƯỜI BỆNH"),
    ("B", "PHẦN B. PHÁT TRIỂN NGUỒN NHÂN LỰC BỆNH VIỆN"),
    ("C", "PHẦN C. HOẠT ĐỘNG CHUYÊN MÔN"),
    ("D", "PHẦN D. HOẠT ĐỘNG CẢI TIẾN CHẤT LƯỢNG"),
    ("E", "PHẦN E. TIÊU CHÍ ĐẶC THÙ CHUYÊN KHOA"),
]

# (mã chương, tên chương, [(mã tiêu chí, tên tiêu chí), …])
CHUONG_TIEU_CHI = [
    ("A1", "CHỈ DẪN, ĐÓN TIẾP, HƯỚNG DẪN NGƯỜI BỆNH", [
        ("A1.1", "Người bệnh được chỉ dẫn rõ ràng, đón tiếp và hướng dẫn khoa học, cụ thể"),
        ("A1.2", "Người bệnh, người nhà người bệnh được chờ đợi trong phòng đầy đủ tiện "
                 "nghi và được vận chuyển phù hợp với tình trạng bệnh tật"),
        ("A1.3", "Cải tiến quy trình khám bệnh, đáp ứng sự hài lòng người bệnh"),
        ("A1.4", "Bệnh viện bảo đảm các điều kiện cấp cứu người bệnh kịp thời"),
        ("A1.5", "Người bệnh được làm các thủ tục đăng ký, khám bệnh theo đúng thứ tự bảo "
                 "đảm tính công bằng và mức ưu tiên"),
        ("A1.6", "Người bệnh được hướng dẫn và bố trí làm xét nghiệm, chẩn đoán hình ảnh, "
                 "thăm dò chức năng theo trình tự thuận tiện"),
    ]),
    ("A2", "ĐIỀU KIỆN CƠ SỞ VẬT CHẤT PHỤC VỤ NGƯỜI BỆNH", [
        ("A2.1", "Người bệnh điều trị nội trú được nằm một người một giường"),
        ("A2.2", "Người bệnh được sử dụng buồng vệ sinh sạch sẽ và đầy đủ các phương tiện"),
        ("A2.3", "Người bệnh được cung cấp vật dụng cá nhân đầy đủ, sạch sẽ, chất lượng tốt"),
        ("A2.4", "Người bệnh được hưởng các tiện nghi bảo đảm sức khỏe, nâng cao thể trạng "
                 "và tâm lý"),
        ("A2.5", "Người khuyết tật được tiếp cận đầy đủ với các khoa, phòng và dịch vụ khám, "
                 "chữa bệnh trong bệnh viện"),
    ]),
    ("A3", "ĐIỀU KIỆN CHĂM SÓC NGƯỜI BỆNH", [
        ("A3.1", "Người bệnh được điều trị trong môi trường, cảnh quan xanh, sạch, đẹp"),
        ("A3.2", "Người bệnh được khám và điều trị trong khoa, phòng gọn gàng, ngăn nắp"),
    ]),
    ("A4", "QUYỀN VÀ LỢI ÍCH CỦA NGƯỜI BỆNH", [
        ("A4.1", "Người bệnh được cung cấp thông tin và tham gia vào quá trình điều trị"),
        ("A4.2", "Người bệnh được tôn trọng quyền riêng tư"),
        ("A4.3", "Người bệnh được nộp viện phí thuận tiện, công khai, minh bạch, chính xác"),
        ("A4.4", "Người bệnh được hưởng lợi từ chủ trương xã hội hóa y tế"),
        ("A4.5", "Người bệnh có ý kiến phàn nàn, thắc mắc hoặc khen ngợi được bệnh viện tiếp "
                 "nhận, phản hồi, giải quyết kịp thời"),
        ("A4.6", "Bệnh viện thực hiện khảo sát, đánh giá sự hài lòng người bệnh và tiến hành "
                 "các biện pháp can thiệp"),
    ]),
    ("B1", "SỐ LƯỢNG VÀ CƠ CẤU NHÂN LỰC BỆNH VIỆN", [
        ("B1.1", "Xây dựng kế hoạch phát triển nhân lực bệnh viện"),
        ("B1.2", "Bảo đảm và duy trì ổn định số lượng nhân lực bệnh viện"),
        ("B1.3", "Bảo đảm cơ cấu chức danh nghề nghiệp và xác định vị trí việc làm của nhân "
                 "lực bệnh viện"),
    ]),
    ("B2", "CHẤT LƯỢNG NGUỒN NHÂN LỰC", [
        ("B2.1", "Nhân viên y tế được đào tạo liên tục và phát triển kỹ năng nghề nghiệp"),
        ("B2.2", "Nhân viên y tế được nâng cao kỹ năng ứng xử, giao tiếp, y đức"),
        ("B2.3", "Bệnh viện duy trì và phát triển bền vững chất lượng nguồn nhân lực"),
    ]),
    ("B3", "CHẾ ĐỘ ĐÃI NGỘ VÀ ĐIỀU KIỆN, MÔI TRƯỜNG LÀM VIỆC", [
        ("B3.1", "Bảo đảm chính sách tiền lương, chế độ đãi ngộ của nhân viên y tế"),
        ("B3.2", "Bảo đảm điều kiện làm việc và vệ sinh lao động cho nhân viên y tế"),
        ("B3.3", "Sức khỏe, đời sống tinh thần của nhân viên y tế được quan tâm và cải thiện"),
        ("B3.4", "Tạo dựng môi trường làm việc tích cực và nâng cao trình độ chuyên môn"),
    ]),
    ("B4", "LÃNH ĐẠO BỆNH VIỆN", [
        ("B4.1", "Xây dựng kế hoạch, chiến lược phát triển bệnh viện và công bố công khai"),
        ("B4.2", "Triển khai thực hiện văn bản chỉ đạo dành cho bệnh viện"),
        ("B4.3", "Bảo đảm chất lượng nguồn nhân lực quản lý bệnh viện"),
        ("B4.4", "Bồi dưỡng, phát triển đội ngũ lãnh đạo và quản lý kế cận"),
    ]),
    ("C1", "AN NINH, TRẬT TỰ VÀ AN TOÀN CHÁY NỔ", [
        ("C1.1", "Bảo đảm an ninh, trật tự bệnh viện"),
        ("C1.2", "Bảo đảm an toàn điện và phòng cháy, chữa cháy"),
    ]),
    ("C2", "QUẢN LÝ HỒ SƠ BỆNH ÁN", [
        ("C2.1", "Hồ sơ bệnh án được lập đầy đủ, chính xác, khoa học"),
        ("C2.2", "Hồ sơ bệnh án được quản lý chặt chẽ, đầy đủ, khoa học"),
    ]),
    ("C3", "CÔNG NGHỆ THÔNG TIN Y TẾ", [
        ("C3.1", "Quản lý tốt cơ sở dữ liệu và thông tin y tế"),
        ("C3.2", "Thực hiện các giải pháp ứng dụng công nghệ thông tin trong quản lý và hoạt "
                 "động chuyên môn"),
    ]),
    ("C4", "PHÒNG NGỪA VÀ KIỂM SOÁT NHIỄM KHUẨN", [
        ("C4.1", "Thiết lập và hoàn thiện hệ thống kiểm soát nhiễm khuẩn"),
        ("C4.2", "Xây dựng và hướng dẫn nhân viên y tế thực hiện các quy trình kiểm soát "
                 "nhiễm khuẩn trong bệnh viện"),
        ("C4.3", "Triển khai chương trình và giám sát tuân thủ vệ sinh tay"),
        ("C4.4", "Giám sát, đánh giá việc triển khai kiểm soát nhiễm khuẩn trong bệnh viện"),
        ("C4.5", "Chất thải rắn y tế được quản lý chặt chẽ, xử lý an toàn và tuân thủ theo "
                 "đúng quy định"),
        ("C4.6", "Chất thải lỏng y tế được quản lý chặt chẽ, xử lý an toàn và tuân thủ theo "
                 "đúng quy định"),
    ]),
    ("C5", "CHẤT LƯỢNG LÂM SÀNG", [
        ("C5.1", "Thực hiện danh mục kỹ thuật theo phân tuyến kỹ thuật"),
        ("C5.2", "Nghiên cứu và triển khai áp dụng các kỹ thuật mới, phương pháp mới"),
        ("C5.3", "Áp dụng các hướng dẫn quy trình kỹ thuật khám bệnh, chữa bệnh và triển "
                 "khai các biện pháp giám sát chất lượng"),
        ("C5.4", "Xây dựng các hướng dẫn chẩn đoán và điều trị"),
        ("C5.5", "Áp dụng các hướng dẫn chẩn đoán và điều trị đã ban hành và giám sát việc "
                 "thực hiện"),
    ]),
    ("C6", "HOẠT ĐỘNG ĐIỀU DƯỠNG VÀ CHĂM SÓC NGƯỜI BỆNH", [
        ("C6.1", "Hệ thống quản lý điều dưỡng được thiết lập đầy đủ và hoạt động hiệu quả"),
        ("C6.2", "Người bệnh được tư vấn, giáo dục sức khỏe khi điều trị và trước khi ra viện"),
        ("C6.3", "Người bệnh được theo dõi, chăm sóc phù hợp với tình trạng bệnh và phân cấp "
                 "chăm sóc"),
    ]),
    ("C7", "DINH DƯỠNG VÀ TIẾT CHẾ", [
        ("C7.1", "Hệ thống tổ chức thực hiện công tác dinh dưỡng và tiết chế được thiết lập "
                 "đầy đủ"),
        ("C7.2", "Bảo đảm cơ sở vật chất thực hiện công tác dinh dưỡng và tiết chế"),
        ("C7.3", "Người bệnh được đánh giá, theo dõi tình trạng dinh dưỡng trong thời gian "
                 "nằm viện"),
        ("C7.4", "Người bệnh được hướng dẫn, tư vấn chế độ ăn phù hợp với bệnh lý"),
        ("C7.5", "Người bệnh được cung cấp chế độ dinh dưỡng phù hợp với bệnh lý trong thời "
                 "gian nằm viện"),
    ]),
    ("C8", "CHẤT LƯỢNG XÉT NGHIỆM", [
        ("C8.1", "Bảo đảm năng lực thực hiện các xét nghiệm theo phân tuyến kỹ thuật"),
        ("C8.2", "Thực hiện quản lý chất lượng các xét nghiệm"),
    ]),
    ("C9", "QUẢN LÝ CUNG ỨNG VÀ SỬ DỤNG THUỐC", [
        ("C9.1", "Bệnh viện thiết lập hệ thống tổ chức hoạt động dược"),
        ("C9.2", "Bảo đảm cơ sở vật chất và các quy trình kỹ thuật cho hoạt động dược"),
        ("C9.3", "Cung ứng thuốc và vật tư y tế tiêu hao đầy đủ, kịp thời, bảo đảm chất lượng"),
        ("C9.4", "Sử dụng thuốc an toàn, hợp lý"),
        ("C9.5", "Thông tin thuốc, theo dõi và báo cáo phản ứng có hại của thuốc kịp thời, "
                 "đầy đủ và có chất lượng"),
        ("C9.6", "Hội đồng thuốc và điều trị được thiết lập và hoạt động hiệu quả"),
    ]),
    ("C10", "NGHIÊN CỨU KHOA HỌC", [
        ("C10.1", "Tích cực triển khai hoạt động nghiên cứu khoa học"),
        ("C10.2", "Áp dụng kết quả nghiên cứu khoa học vào việc cải tiến chất lượng khám, "
                  "chữa bệnh và nâng cao hoạt động bệnh viện"),
    ]),
    ("D1", "THIẾT LẬP HỆ THỐNG VÀ CẢI TIẾN CHẤT LƯỢNG", [
        ("D1.1", "Thiết lập hệ thống quản lý chất lượng bệnh viện"),
        ("D1.2", "Xây dựng, triển khai kế hoạch và đề án cải tiến chất lượng"),
        ("D1.3", "Xây dựng văn hóa chất lượng bệnh viện"),
    ]),
    ("D2", "PHÒNG NGỪA CÁC SỰ CỐ VÀ KHẮC PHỤC", [
        ("D2.1", "Phòng ngừa các nguy cơ, diễn biến bất thường xảy ra với người bệnh"),
        ("D2.2", "Xây dựng hệ thống báo cáo, phân tích sự cố y khoa và tiến hành các giải "
                 "pháp khắc phục"),
        ("D2.3", "Thực hiện các biện pháp phòng ngừa để giảm thiểu các sự cố y khoa"),
        ("D2.4", "Bảo đảm xác định chính xác người bệnh khi cung cấp dịch vụ"),
        ("D2.5", "Phòng ngừa nguy cơ người bệnh bị trượt ngã"),
    ]),
    ("D3", "ĐÁNH GIÁ, ĐO LƯỜNG, HỢP TÁC VÀ CẢI TIẾN CHẤT LƯỢNG", [
        ("D3.1", "Đánh giá chính xác thực trạng và công bố công khai chất lượng bệnh viện"),
        ("D3.2", "Đo lường và giám sát cải tiến chất lượng bệnh viện"),
        ("D3.3", "Hợp tác với cơ quan quản lý trong việc xây dựng công cụ, triển khai, báo "
                 "cáo hoạt động quản lý chất lượng bệnh viện"),
    ]),
    ("E1", "TIÊU CHÍ SẢN KHOA", [
        ("E1.1", "Thiết lập hệ thống tổ chức chăm sóc sản khoa và sơ sinh"),
        ("E1.2", "Hoạt động truyền thông về sức khỏe sinh sản, sức khỏe bà mẹ, trẻ em"),
        ("E1.3", "Thực hành tốt nuôi con bằng sữa mẹ"),
    ]),
    ("E2", "TIÊU CHÍ NHI KHOA", [
        ("E2.1", "Bệnh viện thiết lập hệ thống tổ chức chăm sóc nhi khoa"),
    ]),
]

# ── Kỳ đánh giá ──────────────────────────────────────────────────────────────
#
# ⚠️ MÃ KỲ KHÔNG ĐƯỢC TỊNH TIẾN khi nạp, khác mọi cột ngày khác trong bộ seed.
# "2026-Q2" là một CHUỖI, `seed_reset.shift_value` không đụng tới nó (và không nên
# đụng: dịch kỳ theo ngày cần số học tháng/quý, còn `ten_ky`/`nam`/`so_ky` phải
# tính lại theo — cả một `fix_dim_ky` như `fix_dim_date`, đổi lấy rất ít).
# Hệ quả phải biết: sau khi reset vài tháng, dữ liệu ca mổ/khám đã trôi sang tháng
# khác trong khi kỳ đánh giá vẫn ghi 2026-Q3. Vì thế MỌI truy vấn M10 neo theo
# "KỲ MỚI NHẤT CÓ DỮ LIỆU", không theo `current_date` — cùng quy tắc neo theo ngày
# mới nhất mà m03/m04/m07 đang dùng, chỉ khác đơn vị.
SO_QUY_DANH_GIA = 4          # 4 quý gần nhất — cần ≥2 kỳ mới so được "▲ quý trước"
SO_THANG_KSNK = 6            # 6 tháng gần nhất cho biểu đồ KSNK

# ── 6 chỉ tiêu kiểm soát nhiễm khuẩn ─────────────────────────────────────────
#
# (mã, tên, nhóm, tên tử số, tên mẫu số, hệ số, đơn vị, ngưỡng WHO, ngưỡng nội bộ, chiều tốt)
#
# `nhom_chi_tieu` QUYẾT ĐỊNH CON SỐ HAI CARD, không phải nhãn trang trí:
#   THIET_BI + PHAU_THUAT → gộp vào HAI Rate tổng hợp (chốt với chủ dự án 29/07).
#   TUAN_THU  (vệ sinh tay) → LOẠI khỏi HAI Rate: tử số là 1.842 LƯỢT TUÂN THỦ, cộng
#             vào tử số nhiễm khuẩn thì con số ra vô nghĩa mà vẫn trông hợp lý.
#   CHUNG     (HAI_CHUNG) → cũng LOẠI, vì lý do ngược lại: nó ĐÃ LÀ số tổng hợp toàn
#             viện do phòng KSNK tự tính trên ngày nằm viện. Gộp vào là đếm hai lần.
#             Giữ trên biểu đồ để đối chiếu với số ta tự gộp — hai con số xấp xỉ nhau
#             là dấu hiệu cả hai bên hiểu đúng mẫu số.
CHI_TIEU_KSNK = [
    ("CLABSI", "Nhiễm khuẩn huyết liên quan catheter tĩnh mạch trung tâm", "THIET_BI",
     "Số ca nhiễm khuẩn huyết liên quan catheter TMTT", "Số ngày catheter TMTT",
     1000, "ca/1000 ngày-thiết bị", 1.500, 1.200, "THAP_TOT"),
    ("CAUTI", "Nhiễm khuẩn tiết niệu liên quan ống thông tiểu", "THIET_BI",
     "Số ca nhiễm khuẩn tiết niệu liên quan ống thông", "Số ngày lưu ống thông tiểu",
     1000, "ca/1000 ngày-thiết bị", 2.000, None, "THAP_TOT"),
    ("VAP", "Viêm phổi liên quan thở máy", "THIET_BI",
     "Số ca viêm phổi liên quan thở máy", "Số ngày thở máy",
     1000, "ca/1000 ngày-thở máy", 5.000, 4.000, "THAP_TOT"),
    ("SSI", "Nhiễm khuẩn vết mổ", "PHAU_THUAT",
     "Số ca nhiễm khuẩn vết mổ", "Số ca phẫu thuật trong kỳ",
     100, "% ca phẫu thuật", 2.000, None, "THAP_TOT"),
    ("HAI_CHUNG", "Nhiễm khuẩn bệnh viện chung (toàn viện)", "CHUNG",
     "Số ca nhiễm khuẩn bệnh viện mới mắc", "Số ngày nằm viện tích lũy",
     1000, "ca/1000 ngày nằm viện", 5.000, None, "THAP_TOT"),
    # CHIỀU NGƯỢC. Thiếu `chieu_tot` thì 87,7% tuân thủ (rất tốt) bị tô đỏ vì
    # "vượt ngưỡng 80" — lỗi hiển thị mà không ai nghi ngờ dữ liệu.
    ("VST", "Tỷ lệ tuân thủ vệ sinh tay của nhân viên y tế", "TUAN_THU",
     "Số lượt tuân thủ vệ sinh tay", "Số cơ hội vệ sinh tay được quan sát",
     100, "% cơ hội", 80.000, 85.000, "CAO_TOT"),
]

# Chỉ tiêu nào giám sát ở khoa nào. Mã khoa lấy từ DEPTS — KHÔNG bịa mã mới
# (ICU/HSTC/NGOAI_TH như mẫu file import của spec), nếu không `fact` treo khoá
# ngoại và bảng "theo khoa" hiện dòng trống.
KHOA_GIAM_SAT = {
    "CLABSI": ["PB001", "PB005"],        # Cấp cứu, Tim mạch — nơi đặt catheter TMTT
    "CAUTI": ["PB001", "PB007"],         # Cấp cứu, Nội tổng hợp
    "VAP": ["PB001"],                    # Cấp cứu — nơi thở máy
    "SSI": ["PB002", "PB004"],           # Sản khoa (mổ lấy thai), Ung bướu
    "HAI_CHUNG": ["TOAN_VIEN"],
    "VST": ["TOAN_VIEN"],
}
# Mã đơn vị ảo cho chỉ tiêu chấm ở CẤP VIỆN. Chuỗi, không phải NULL: NULL nằm
# trong khoá ghép thì dòng rơi khỏi filter upsert và nạp lại là nhân đôi.
TOAN_VIEN = "TOAN_VIEN"

# ── Sự cố y khoa ─────────────────────────────────────────────────────────────
LOAI_SU_CO = [
    (1, "NC0", "Sự cố suýt xảy ra (near-miss) — đã được phát hiện và ngăn chặn kịp "
               "thời trước khi ảnh hưởng tới người bệnh"),
    (2, "NC1", "Tổn thương nhẹ — người bệnh tự hồi phục hoặc không cần can thiệp điều trị"),
    (3, "NC2", "Tổn thương trung bình — cần can thiệp điều trị, kéo dài thời gian nằm "
               "viện, có thể ảnh hưởng chức năng tạm thời"),
    (4, "NC3", "Tổn thương nặng — cần cấp cứu/can thiệp điều trị lớn, gây mất chức năng "
               "vĩnh viễn hoặc tử vong"),
]
NEAR_MISS_MA = "NC0"
PHAN_LOAI_NEAR_MISS, PHAN_LOAI_SU_CO = "Near-miss", "Sự cố"

# (mã, mô tả, là trạng thái ĐÃ ĐÓNG). Thứ tự = tiến trình xử lý RCA.
TRANG_THAI_RCA = [
    ("RCA_DTRA", "Đang điều tra", False),
    ("RCA_PTICH", "Đã hoàn thành phân tích nguyên nhân gốc", False),
    ("RCA_KPHUC", "Đã có hành động khắc phục, đang theo dõi hiệu lực", False),
    ("RCA_DONG", "Đã đóng hồ sơ", True),
]
RCA_DONG = "RCA_DONG"

# Hạn xử lý RCA theo mức độ (ngày). Càng nặng càng gấp — NC3 phải điều tra trong
# tuần, near-miss cho một tháng.
DEADLINE_NGAY = {"NC0": 30, "NC1": 30, "NC2": 15, "NC3": 7}

# Kịch bản sự cố: (mức NC, khoa, mô tả). Viết theo tình huống THẬT thường gặp
# trong báo cáo an toàn người bệnh — mô tả bịa kiểu "sự cố loại 3 tại khoa 5" thì
# không ai soi ra được dữ liệu sai, và cũng không dùng để tập huấn được.
KICH_BAN_SU_CO = [
    ("NC0", "PB006", "Suýt phát nhầm thuốc cho hai người bệnh trùng họ tên — điều dưỡng "
                     "phát hiện khi đối chiếu ngày sinh trước lúc đưa thuốc"),
    ("NC0", "PB003", "Y lệnh ghi liều paracetamol theo người lớn cho bệnh nhi 14kg — dược "
                     "sĩ chặn lại khi duyệt đơn"),
    ("NC0", "PB001", "Bơm tiêm điện cài sai tốc độ truyền, điều dưỡng ca sau phát hiện khi "
                     "bàn giao, chưa truyền vào người bệnh"),
    ("NC0", "PB002", "Mẫu bệnh phẩm dán nhầm nhãn, phát hiện tại phòng xét nghiệm do lệch "
                     "giới tính với chỉ định"),
    ("NC0", "PB007", "Chuẩn bị nhầm dịch truyền Kali clorid chưa pha loãng, kiểm tra chéo "
                     "hai điều dưỡng phát hiện trước khi treo chai"),
    ("NC0", "PB005", "Hồ sơ bệnh án của hai người bệnh để lẫn khay, phát hiện trước khi bác "
                     "sĩ ra y lệnh"),
    ("NC1", "PB007", "Người bệnh bị thoát mạch khi truyền tĩnh mạch ngoại vi, sưng nề nhẹ "
                     "vùng mu bàn tay, tự hồi phục sau chườm"),
    ("NC1", "PB003", "Trẻ bị trầy xước da khi tháo băng dính cố định kim luồn"),
    ("NC1", "PB006", "Người bệnh choáng váng sau lấy máu tĩnh mạch, nằm nghỉ 15 phút thì ổn định"),
    ("NC1", "PB004", "Chậm phát thuốc giảm đau 90 phút so với y lệnh do sai sót bàn giao ca"),
    ("NC1", "PB002", "Sản phụ bị bầm tím vùng tiêm do kỹ thuật tiêm bắp chưa đúng"),
    ("NC2", "PB007", "Kê đơn quá liều paracetamol (4g/ngày kéo dài 3 ngày), người bệnh tăng "
                     "men gan, phải theo dõi và điều trị hỗ trợ thêm 2 ngày"),
    ("NC2", "PB001", "Đặt sai vị trí ống thông dạ dày, người bệnh sặc, phải nội soi kiểm tra "
                     "và lùi lịch ăn qua sonde"),
    ("NC2", "PB005", "Phản ứng phản vệ độ II sau tiêm kháng sinh chưa khai thác kỹ tiền sử "
                     "dị ứng, xử trí cấp cứu kịp thời"),
    ("NC2", "PB004", "Truyền nhầm tốc độ hóa chất, người bệnh nôn nhiều và tụt huyết áp, "
                     "phải ngừng truyền và bù dịch"),
    ("NC2", "PB002", "Rách tầng sinh môn độ III không được phát hiện ngay sau sinh, phải "
                     "khâu lại trong ngày"),
    ("NC2", "PB003", "Trẻ tuột kim luồn khi truyền dịch ban đêm, mất 4 giờ dịch điều trị"),
    ("NC3", "PB007", "Người bệnh cao tuổi trượt ngã trong nhà vệ sinh buồng bệnh — gãy cổ "
                     "xương đùi, phải phẫu thuật kết hợp xương"),
    ("NC3", "PB001", "Chậm nhận diện dấu hiệu nhiễm khuẩn huyết ở người bệnh cấp cứu, khởi "
                     "động kháng sinh muộn hơn 3 giờ so với phác đồ"),
    ("NC3", "PB004", "Sốc phản vệ độ III sau truyền hóa chất, phải chuyển hồi sức tích cực"),
]
# Số sự cố sinh ra cho THÁNG NEO (tháng có ANCHOR) và cho 2 tháng trước đó. Tháng
# neo nhiều hơn để bảng "Sự cố y khoa trong tháng" không mỏng dính, và để 4 card
# NC0–NC3 đều có số khác 0.
SU_CO_THANG_NEO, SU_CO_THANG_TRUOC = 12, 8


# ── DANH MỤC TÀI CHÍNH — doanh thu · viện phí · hồ sơ BHYT (M06) ─────────────
#
# KHÁC M10 Ở CHỖ CĂN BẢN: chất lượng/ATNB là dữ liệu phòng ban NỘP theo kỳ, không
# suy ra được từ hoạt động khám chữa bệnh. Tài chính thì NGƯỢC LẠI — mỗi đồng
# doanh thu phải truy ngược được về một lượt khám, một xét nghiệm, một ca mổ hay
# một ngày giường CÓ THẬT trong M01–M04. Vì thế `gen_tai_chinh` là hàm DUY NHẤT
# của bộ sinh nhận vào gần như toàn bộ fact đã sinh trước đó, và chạy SAU CÙNG.
#
# Hệ quả phải nhớ: sửa bất kỳ thứ gì ở M01–M04 là doanh thu đổi theo. Đó là chủ ý
# — bộ seed mà doanh thu bịa rời khỏi hoạt động thì mọi bài đối chiếu
# "chỉ định vs thanh toán" đều vô nghĩa.

# (khoá, tên, nhóm). Danh mục ĐÓNG 4 dòng, id cố định — xem `DimDoiTuongThanhToan`.
DOI_TUONG_TT = [
    (1, "BHYT", "Có BH"),
    (2, "Viện phí", "Không BH"),
    (3, "Dịch vụ", "Không BH"),
    (4, "BH tư nhân", "Có BH"),
]
DT_BHYT, DT_VIEN_PHI, DT_DICH_VU, DT_BH_TU = 1, 2, 3, 4

# Cơ cấu chi trả theo đối tượng: (quỹ BHYT trả, BẢO HIỂM TƯ NHÂN trả, bệnh nhân
# CÙNG CHI TRẢ). Phần còn lại là bệnh nhân TỰ TRẢ (`bntt`).
#
# ⚠️ QUỸ BHYT VÀ BẢO HIỂM TƯ NHÂN LÀ HAI KHÁI NIỆM KHÁC HẲN NHAU — tách 03/08/2026.
# Bản cũ khai `DT_BH_TU: (0.70, 0.20)`, tức đổ 70% doanh thu bảo hiểm tư nhân vào
# chính cột `bhyt_tra`. Hậu quả đo trên .60 ngày 03/08/2026: bảng "Doanh thu theo
# ngày" báo "Phần BHYT 167,06 triệu" trong khi biểu đồ "Phân loại doanh thu" báo
# nhóm BHYT chỉ 107,91 triệu — chênh đúng 60,15 triệu là tiền BH tư nhân bị tính
# thành tiền quỹ BHYT. Không có cách nào tách lại từ dữ liệu đã nạp.
#
# `bncct` (bệnh nhân cùng chi trả) CHỈ dùng cho nhóm BHYT: đó là khái niệm pháp lý
# của BHYT, không áp cho bảo hiểm tư nhân. Phần bệnh nhân BH tư nhân tự bỏ ra vào
# thẳng `bntt`.
#
# BỐN CỘT PHẢI CÙNG KHÁC 0 VỚI ÍT NHẤT MỘT ĐỐI TƯỢNG: `bhyt_tra`, `bh_tu_tra`,
# `bncct`, `bntt` là bốn cột riêng trên fact, và bộ dữ liệu mà một cột luôn bằng 0
# thì không phân biệt được "không ai trả đồng nào" với "cột chưa bao giờ được nạp".
CO_CAU_CHI_TRA = {
    DT_BHYT:    (0.80, 0.0, 0.15),   # 80% quỹ BHYT · 15% cùng chi trả · 5% ngoài danh mục
    DT_VIEN_PHI: (0.0, 0.0, 0.0),    # tự trả toàn bộ
    DT_DICH_VU: (0.0, 0.0, 0.0),
    DT_BH_TU:   (0.0, 0.70, 0.0),    # bảo hiểm TƯ NHÂN trả 70% · 30% bệnh nhân tự trả
}
# ── HỆ SỐ GIÁ THEO ĐỐI TƯỢNG THANH TOÁN (thêm 04/08/2026) ────────────────────
#
# VÌ SAO CẦN. Trước đó `_cd()` lấy giá PHẲNG từ danh mục cho mọi bệnh nhân, nên
# `dim_doi_tuong_thanh_toan` và `fact_chi_dinh_dich_vu` không nối với nhau ở chỗ
# quan trọng nhất là TIỀN. Hậu quả đo được trên .60 ngày 04/08/2026:
#
#     Viện phí   10 BN ·  98 phiếu · TB 827.255đ
#     Dịch vụ     6 BN ·  50 phiếu · TB 228.580đ   ← RẺ HƠN 3,6 lần
#
# Nhóm "Dịch vụ" là khám theo yêu cầu — đắt hơn khung nhà nước mới là lý do nó tồn
# tại. Bộ dữ liệu nói ngược lại, nên biểu đồ "Phân loại doanh thu" dẫn người đọc
# đi sai hướng: nhìn vào tưởng bệnh nhân dịch vụ đem lại ít tiền hơn viện phí
# thường, trong khi thực tế ngược lại. Chênh lệch cũ chỉ là ngẫu nhiên do hai nhóm
# dùng những dịch vụ khác nhau, không phải một tín hiệu nào cả.
#
# BHYT và Viện phí CÙNG hệ số 1.0 — hai nhóm này dùng CHUNG khung giá nhà nước,
# khác nhau ở chỗ CÓ QUỸ CHI TRẢ hay không (xem `CO_CAU_CHI_TRA`), không phải ở
# đơn giá. Đừng "sửa cho khác nhau" để biểu đồ đẹp hơn.
#
# ⚠️ ĐÂY LÀ THAM SỐ MÔ HÌNH, KHÔNG PHẢI CON SỐ PHÁP LÝ. Giá theo yêu cầu do từng
# bệnh viện tự xây trong trần của Bộ Y tế, nên 2.5 chỉ là mức hợp lý cho một bệnh
# viện hạng II để biểu đồ có dáng đúng. Có bảng giá thật thì thay ở đây.
HE_SO_GIA = {
    DT_BHYT:     1.00,   # khung giá khám chữa bệnh BHYT
    DT_VIEN_PHI: 1.00,   # cùng khung nhà nước, chỉ không có quỹ chi trả
    DT_BH_TU:    1.80,   # giá theo yêu cầu — hãng bảo hiểm chi trả phần lớn
    DT_DICH_VU:  2.50,   # giá theo yêu cầu, tự chọn bác sĩ / phòng
}

# Phân bố đối tượng trên 50 bệnh nhân. Tổng = 50; tỷ trọng theo dáng thật của
# tuyến tỉnh (BHYT áp đảo), KHÔNG chia đều: chia đều thì biểu đồ cơ cấu doanh thu
# ra 4 miếng bằng nhau và không nhìn ra được gì.
PHAN_BO_DOI_TUONG = [DT_BHYT] * 31 + [DT_VIEN_PHI] * 10 + [DT_DICH_VU] * 6 + [DT_BH_TU] * 3

# Giá dịch vụ (VNĐ) — theo khung giá viện phí hạng II thường gặp, KHÔNG bốc ngẫu
# nhiên: giá bịa thì "Cấy máu 4.200.000đ" nằm ngay trên màn hình mà vẫn qua được
# mọi bất biến máy kiểm (bài học `BAC_GIA` của M07).
GIA_KHAM = [("DV_KHAM01", "Khám bệnh thường", 150000),
            ("DV_KHAM02", "Khám cấp cứu", 250000)]
GIA_XN = {"XN_CBC": 65000, "XN_HGB": 30000, "XN_PLT": 35000, "XN_GLU": 25000,
          "XN_K": 28000, "XN_NA": 28000, "XN_CRE": 32000, "XN_TRO": 210000,
          "XN_CUL": 320000, "XN_URI": 180000}
GIA_CDHA = {"CT_SO_NAO": 1200000, "CT_NGUC": 1650000, "CT_BUNG": 1650000,
            "MRI_SO_NAO": 2200000, "MRI_COT_SONG": 2200000,
            "XQ_NGUC": 120000, "XQ_CHI": 120000}
GIA_PHAU_THUAT = {"DV_PT01": 6500000, "DV_PT02": 8200000, "DV_PT03": 4800000,
                  "DV_PT04": 42000000, "DV_PT05": 4200000, "DV_PT06": 9500000,
                  "DV_PT07": 7200000, "DV_PT08": 5200000}
# Ngày giường theo LOẠI giường của `_beds()` (Thường / Dịch vụ / Hồi sức):
# loại giường → (mã dịch vụ, đơn giá).
GIA_GIUONG = {"Thường": ("DV_GB_TH", 180000),
              "Dịch vụ": ("DV_GB_DV", 450000),
              "Hồi sức": ("DV_GB_HS", 1250000)}
# Thuốc & vật tư THU TIỀN — dùng LẠI MÃ của danh mục kho M07, đúng như `dim_vat_tu`
# của M04 làm. Một mặt hàng một mã trên cả ba module thì "thuốc bán ra" đối chiếu
# được với "thuốc xuất kho"; đặt mã riêng cho M06 là cắt đứt mối nối đó.
GIA_THUOC = {"T0001": 1200, "T0007": 62000, "T0015": 12000, "T0016": 12000,
             "T0030": 2500, "T0031": 28000, "T0034": 78000, "T0004": 32000}
# Thuốc dùng thường quy ở buồng bệnh, tách khỏi thuốc mê / giảm đau sau mổ:
# T0034 Propofol là thuốc mê tĩnh mạch, T0004 Morphin là giảm đau bậc 3 — hai thứ
# đó chỉ xuất hiện ở đợt CÓ CA MỔ.
THUOC_NOI_TRU = ["T0001", "T0007", "T0015", "T0016", "T0030", "T0031"]
THUOC_HAU_PHAU = ["T0034", "T0004"]
GIA_VAT_TU = {"VT0401": 2500, "VT0402": 12000, "VT0403": 15000, "VT0404": 9000,
              "VT0405": 18000, "VT0406": 65000, "VT0407": 42000, "VT0408": 6000,
              "VT0409": 85000, "VT0410": 2400000, "VT0411": 320000,
              "VT0412": 3800000}

# Nhân sự tài chính — 6 người THÊM vào `dim_nhan_vien` (NV051..NV056).
#
# ⚠️ SINH BẰNG RNG RIÊNG, không dùng chung `rng` của `gen_dims`. Chèn thêm lời gọi
# rng vào giữa dòng chảy chung sẽ XÊ DỊCH toàn bộ chuỗi ngẫu nhiên phía sau và làm
# đổi trắng 40 file CSV của M01–M04 trong một thay đổi lẽ ra chỉ thêm 6 dòng —
# cùng lý do M10 dùng `random.Random(seed + 10)`.
NHAN_SU_TAI_CHINH = [("Kế toán viện phí", 4), ("Giám định BHYT", 2)]
NHAN_SU_TC_SEED = 20260706

# 20 mã ICD-10 hay gặp nhất trong hồ sơ BHYT của tuyến tỉnh, kèm khoa thường gặp.
# Khoa đi kèm để hồ sơ BHYT của khoa Sản không mang mã bệnh phổi.
MA_BENH_ICD10 = [
    ("J18.9", "Viêm phổi, không xác định", "PB007"),
    ("J44.1", "Bệnh phổi tắc nghẽn mạn tính có đợt cấp", "PB007"),
    ("J22", "Nhiễm khuẩn đường hô hấp dưới cấp, không xác định", "PB007"),
    ("I10", "Tăng huyết áp vô căn (nguyên phát)", "PB005"),
    ("I21.9", "Nhồi máu cơ tim cấp, không xác định", "PB005"),
    ("I50.0", "Suy tim sung huyết", "PB005"),
    ("I63.9", "Nhồi máu não, không xác định", "PB005"),
    ("E11.9", "Đái tháo đường týp 2 không có biến chứng", "PB007"),
    ("E11.5", "Đái tháo đường týp 2 có biến chứng mạch máu ngoại vi", "PB007"),
    ("K35.8", "Viêm ruột thừa cấp khác và không xác định", "PB006"),
    ("K80.2", "Sỏi túi mật không có viêm túi mật", "PB006"),
    ("K29.7", "Viêm dạ dày, không xác định", "PB006"),
    ("N39.0", "Nhiễm khuẩn đường tiết niệu, vị trí không xác định", "PB007"),
    ("N20.0", "Sỏi thận", "PB006"),
    ("O80", "Đẻ thường một thai", "PB002"),
    ("O82", "Đẻ một thai bằng mổ lấy thai", "PB002"),
    ("A09", "Tiêu chảy và viêm dạ dày - ruột do nhiễm khuẩn", "PB003"),
    ("J06.9", "Nhiễm khuẩn đường hô hấp trên cấp, không xác định", "PB003"),
    ("C50.9", "U ác của vú, không xác định vị trí", "PB004"),
    ("C34.9", "U ác của phế quản và phổi, không xác định", "PB004"),
    ("C16.9", "U ác của dạ dày, không xác định", "PB004"),
    ("S72.0", "Gãy cổ xương đùi", "PB006"),
    # Khoa Cấp cứu cũng là khoa NỘI TRÚ (6 giường) nên hồ sơ BHYT của nó cần mã
    # bệnh riêng; thiếu thì bộ sinh rơi về "bốc trong toàn danh mục" và cấp mã sản
    # khoa cho bệnh nhân nam.
    ("S06.0", "Chấn động não", "PB001"),
    ("R55", "Ngất và trụy mạch", "PB001"),
]
# Mã bệnh CHỈ dùng được cho sản phụ. Đây là ràng buộc của MÃ, không của khoa —
# khoa Sản chỉ nhận sản phụ nên vế kia tự đúng, nhưng hồ sơ lịch sử bốc khoa tự do
# thì vẫn cần chặn ở đây.
ICD_SAN_KHOA = {"O80", "O82"}
ICD_CHI_NU = ICD_SAN_KHOA | {"C50.9"}       # u vú: giữ cho bệnh nhân nữ

# Trạng thái hồ sơ BHYT do cơ quan bảo hiểm trả — danh mục ĐÓNG 4 mã.
# `la_ket_qua_cuoi` = BHXH ĐÃ trả lời (mẫu số của denial rate và days in A/R).
TRANG_THAI_HS_BHYT = [
    ("CHUA_GUI", "CHƯA GỬI", False),
    ("DANG_XU_LY", "ĐANG XỬ LÝ", False),
    ("CHAP_NHAN", "CHẤP NHẬN", True),
    ("TU_CHOI", "TỪ CHỐI", True),
]
TT_CHUA_GUI, TT_DANG_XU_LY, TT_CHAP_NHAN, TT_TU_CHOI = (
    "CHUA_GUI", "DANG_XU_LY", "CHAP_NHAN", "TU_CHOI")

KQ_OK, KQ_CAN_SUA = "OK", "Cần sửa"

# Lỗi RPA phát hiện khi đối soát nội bộ: (mô tả lỗi, đề xuất xử lý, hệ số rủi ro
# trên tổng chi). Lấy theo nhóm lỗi xuất toán thường gặp — mô tả bịa kiểu "lỗi
# loại 2" thì kế toán không dùng bảng cảnh báo để làm gì được.
LOI_RPA = [
    ("Mã ICD chính không tương thích với dịch vụ kỹ thuật đã chỉ định",
     "Rà lại chẩn đoán ra viện, sửa mã ICD trước khi xuất XML", 0.11),
    ("Chỉ định cận lâm sàng vượt định mức của phác đồ, thiếu chỉ định của bác sĩ điều trị",
     "Bổ sung y lệnh và biện giải trong bệnh án, hoặc loại khỏi đề nghị thanh toán", 0.06),
    ("Ngày giường đề nghị nhiều hơn số ngày điều trị thực tế trên hồ sơ",
     "Đối chiếu lại sự kiện giường, cắt phần chênh khỏi đề nghị", 0.08),
    ("Thuốc ngoài danh mục BHYT được kê vào phần đề nghị thanh toán",
     "Chuyển phần thuốc ngoài danh mục sang bệnh nhân tự trả", 0.05),
    ("Dịch vụ kỹ thuật trùng trong cùng một ngày điều trị",
     "Xoá dòng trùng, giữ một lần chỉ định", 0.04),
    ("Thiếu chữ ký giám định trên biên bản hội chẩn của ca phẫu thuật",
     "Bổ sung biên bản hội chẩn có đủ chữ ký rồi nộp lại", 0.09),
    ("Sai mức hưởng BHYT so với thẻ (áp 100% cho thẻ mức 80%)",
     "Áp lại mức hưởng theo thẻ, tính lại phần cùng chi trả", 0.07),
]

# Số ngày cơ quan BHXH trả kết quả, tính từ lúc gửi hồ sơ. Days in A/R mục tiêu
# ≤ 45 ngày, nên dải này để card nằm trong vùng đạt mà vẫn có ca chậm.
NGAY_BHXH_TRA = (12, 38)
# Cứ N hồ sơ (tính theo thứ tự ra viện) thì một hồ sơ bị TỪ CHỐI. Mục tiêu spec là
# denial rate < 5%, nên N phải đủ lớn để tỷ lệ nằm dưới ngưỡng — nhưng KHÁC 0:
# card luôn bằng 0 thì không phân biệt được "không có hồ sơ bị từ chối" với "câu
# đếm hỏng". Với bộ hiện tại ra 1/31 ≈ 3,2%.
CU_MOI_N_HO_SO_TU_CHOI = 25
# Hồ sơ đối soát ĐÚNG NGÀY NEO có lỗi RPA. Card "Sai lệch RPA phát hiện" lọc theo
# ngày đối soát hiện tại, nên phải ép có mặt — không thì card ra 0 và trông như hỏng.
SO_HO_SO_LOI_HOM_NAY = 3
# Tổng hồ sơ BHYT trong bộ seed. Đủ để clean claim rate / denial rate có mẫu số
# nói được điều gì (dưới ~30 thì mỗi hồ sơ đổi trạng thái là tỷ lệ nhảy vài phần trăm).
SO_HO_SO_BHYT = 56
HO_SO_LUI_NGAY = 75            # trải hồ sơ trong 75 ngày gần nhất

# Kế hoạch doanh thu: SUY NGƯỢC TỪ DOANH THU THẬT của bộ seed, không gõ tay.
# kế hoạch = doanh thu thực / hệ số ⇒ card "% kế hoạch" luôn rơi vào vùng nói được
# điều gì, kể cả sau khi ai đó đổi số lượt khám. Gõ tay một con số tuyệt đối thì
# lần sau sửa M01 là card hiện 12% hoặc 480%.
KH_HE_SO_DAT = 0.92            # tháng có dữ liệu: đạt ~92% kế hoạch
KH_THANG_TRUOC, KH_THANG_SAU = 3, 1   # phủ kế hoạch cho 3 tháng trước + 1 tháng sau
# Kế hoạch của tháng KHÔNG có dữ liệu suy từ tháng neo, nhân hệ số này để đường kế
# hoạch không phẳng lì.
KH_HE_SO_THANG_KHAC = [0.94, 0.97, 1.0, 1.0, 1.05]

# Tạm ứng nội trú (VNĐ) — nộp lúc nhập viện, KHÔNG PHẢI DOANH THU.
TAM_UNG_MUC = [3000000, 5000000, 8000000, 12000000]


# ── KỊCH BẢN HÀNH TRÌNH — 50 bệnh nhân, mỗi người MỘT kịch bản ───────────────
#
# ĐÂY LÀ TRUNG TÂM CỦA BỘ SEED. Mọi fact của M01→M04 đều sinh RA TỪ bảng này,
# nên "bệnh nhân đang chờ CLS ở M01" CHẮC CHẮN có dòng trong `fact_ket_qua_xn`,
# và "ca mổ ở M04" CHẮC CHẮN thuộc một bệnh nhân đang có giường ở M02.
#
# VÌ SAO PHẢI LIỆT KÊ TAY THAY VÌ BỐC NGẪU NHIÊN: độ phủ trạng thái phải là HỆ
# QUẢ CỦA CẤU TRÚC, không phải của may rủi. Bản cũ bốc ngẫu nhiên 1.695 lượt khám
# trên 50 bệnh nhân (34 lượt/người!) rồi trông chờ mọi trạng thái đều xuất hiện —
# nó có xuất hiện, nhưng vì BÃO HOÀ chứ không vì có quan hệ nhân quả, và không có
# cách nào biết một trạng thái vắng mặt là do dữ liệu hay do truy vấn hỏng.
#
# (mã kịch bản, số BN, mô tả)
KICH_BAN = [
    # — Ngoại trú, chưa xong (24 BN) —
    ("CHO_KHAM",        3, "Đang chờ khám, thường"),
    ("CHO_CAPCUU",      3, "Cấp cứu ĐANG CHỜ, CHƯA phân công BS → /emergency-unassigned"),
    ("CAPCUU_DANGKHAM", 2, "Cấp cứu đã phân công, đang khám"),
    ("DANG_KHAM",       4, "Đang khám, chưa chỉ định CLS"),
    ("XONG_KHONG_CLS",  4, "Khám xong, KHÔNG chỉ định XN (trang_thai_xn_id = 6)"),
    ("XN_DANG_CHO",     3, "Đang khám, XN chưa trả kết quả (đủ 3 bậc CĐ/LM/TH)"),
    ("XN_DA_TRA",       3, "Khám xong, XN đã trả — có ca CRITICAL và ca bất thường"),
    ("CO_CDHA",         2, "Khám xong, có CĐHA (1 chưa đọc + 1 đã trả)"),
    # — Nội trú (26 BN) —
    ("NOITRU_DANG",     8, "Cấp cứu → nhập viện, ĐANG điều trị (1 ca nguy kịch)"),
    ("NOITRU_MO_XONG",  6, "Đang nội trú + ca mổ ĐÃ kết thúc"),
    ("NOITRU_DANG_MO",  2, "Đang nội trú + ca mổ CHƯA đóng → phòng mổ trạng thái 3"),
    ("MO_TAI_BIEN",     3, "Ca mổ có tai biến — phủ đủ mã 1 · 2 · 3"),
    ("MO_TU_VONG",      2, "Tử vong sau mổ — phủ mã 1 (trên bàn mổ) và 2 (sau 24h)"),
    ("RA_VIEN",         5, "Đã ra viện (trang_thai = 0, có sự kiện giải phóng giường)"),
]

# Kịch bản nào có nằm viện — quyết định việc cấp giường và sinh fact_dieu_tri.
KB_NOI_TRU = {"NOITRU_DANG", "NOITRU_MO_XONG", "NOITRU_DANG_MO",
              "MO_TAI_BIEN", "MO_TU_VONG", "RA_VIEN"}
# Kịch bản nào có ca mổ.
KB_CO_MO = {"NOITRU_MO_XONG", "NOITRU_DANG_MO", "MO_TAI_BIEN", "MO_TU_VONG"}
# Kịch bản nào có xét nghiệm.
KB_CO_XN = {"XN_DANG_CHO", "XN_DA_TRA", "NOITRU_DANG", "NOITRU_MO_XONG",
            "NOITRU_DANG_MO", "MO_TAI_BIEN", "MO_TU_VONG", "RA_VIEN"}

# Cửa sổ lịch sử cho biểu đồ xu hướng. Lượt khám lịch sử dùng LẠI chính 50 bệnh
# nhân đó (một người tái khám nhiều lần là chuyện thật), nên không phải phình
# dim_benh_nhan chỉ để vẽ được đường xu hướng.
LICH_SU_NGAY = 89          # M01 flow-daily + M03 kpi-daily có nút 90 ngày
LICH_SU_MO_NGAY = 30       # M04 không có widget 90 ngày


# ── Dân số: gán kịch bản cho 50 bệnh nhân ────────────────────────────────────
def gen_population(dims) -> list[dict]:
    """Mỗi bệnh nhân đúng MỘT kịch bản. Gán theo thứ tự, không bốc ngẫu nhiên —
    cùng `--seed` thì BN nào thuộc kịch bản nào cũng cố định, tra lỗi mới lần được."""
    bn = dims["dim_benh_nhan"]
    if sum(n for _, n, _ in KICH_BAN) != len(bn):
        raise SystemExit(f"KICH_BAN cộng {sum(n for _, n, _ in KICH_BAN)} ≠ {len(bn)} bệnh nhân")
    pop, i = [], 0
    for kb, n, _ in KICH_BAN:
        for _ in range(n):
            pop.append({"bn": bn[i], "kb": kb, "stt": i + 1})
            i += 1
    return pop


def _vai(dims, vt):
    return [n["ma_nhan_vien"] for n in dims["dim_nhan_vien"] if n["vai_tro"] == vt]


def bs_dieu_tri_theo_khoa(dims) -> dict[str, list[str]]:
    """{mã khoa: bác sĩ điều trị của khoa đó}. `gen_dims` chia khoa VÒNG TRÒN nên
    khoa nào cũng có ít nhất 2 người — thiếu là lỗi cấu hình nhân sự, báo ngay."""
    out: dict[str, list[str]] = {}
    for n in dims["dim_nhan_vien"]:
        if n["vai_tro"] == "BS điều trị":
            out.setdefault(n["ma_khoa"], []).append(n["ma_nhan_vien"])
    thieu = [d for d, _, _ in DEPTS if not out.get(d)]
    if thieu:
        raise SystemExit(f"Khoa không có bác sĩ điều trị nào: {thieu}")
    return out


def _row_kcb(stt, p, khoa, bs, tt_kham, tt_xn, tt_tt, ylenh, cap_cuu, nhap_vien, moc, ngay):
    """Dựng 1 dòng lượt khám. `moc` = dict {tên cột thời gian: datetime|None}.

    TRẠNG THÁI ĐƯỢC SUY RA TỪ MỐC THỜI GIAN, không gán tự do — nhờ vậy không thể
    tái diễn lỗi "khai đã trả kết quả nhưng mọi mốc XN đều NULL" của bộ seed cũ.
    """
    return {
        "so_kham_benh_id": f"SK{ngay.strftime('%Y%m%d')}-{stt:04d}",
        "benh_nhan_ma": p["ma_benh_nhan"], "benh_nhan_ten": p["ten_benh_nhan"],
        "ma_nhan_vien": bs or "", "ma_phong_ban": khoa,
        "trang_thai_kham_id": tt_kham, "trang_thai_xn_id": tt_xn,
        "ma_tt_thanh_toan": tt_tt, "trang_thai_ylenh_thuoc": ylenh,
        "is_ca_cap_cuu": b(cap_cuu), "is_phan_cong_KCB": b(bool(bs)),
        "trang_thai_nhap_vien": b(nhap_vien),
        **{c: iso(moc.get(c)) for c in TIME_COLS_KCB},
    }


def gen_hanh_trinh(rng, dims, pop, beds, lich):
    """Sinh TOÀN BỘ fact của M01–M04 từ 50 hành trình. Trả về dict các bảng.

    Thứ tự sinh phản ánh thứ tự nghiệp vụ THẬT: khám → (chỉ định CLS) → nhập viện
    → mổ → tiêu hao vật tư. Mỗi bước đọc kết quả của bước trước, nên không có
    bảng nào "tự bịa" bệnh nhân/khoa/bác sĩ riêng.
    """
    bs_kham = _vai(dims, "BS điều trị")
    bs_theo_khoa = bs_dieu_tri_theo_khoa(dims)
    bs_pt, bs_gm = _vai(dims, "BS phẫu thuật"), _vai(dims, "BS gây mê")
    dd, ktv = _vai(dims, "Điều dưỡng"), _vai(dims, "KTV")

    kcb, dieu_tri, su_kien, kq_xn, cdha, ca_mo = [], [], [], [], [], []
    giuong_dang_dung = set()
    luot_id, ev_id, xn_id, ha_id = LUOT_BASE, EVENT_BASE, 0, 0
    # Giường CHIA THEO KHOA, không còn một hàng đợi chung đã trộn: khoa phải chọn
    # được TRƯỚC (theo tuổi/giới bệnh nhân) rồi mới lấy giường của khoa đó. Bản
    # trước bốc giường trước rồi lấy khoa của giường làm khoa điều trị — khoa vì
    # thế hoàn toàn ngẫu nhiên so với người bệnh.
    bed_pool: dict[str, list[str]] = {}
    for g in beds:
        bed_pool.setdefault(g["ward"], []).append(g["ma"])
    for ds in bed_pool.values():
        rng.shuffle(ds)

    for rec in pop:
        kb, p, stt = rec["kb"], rec["bn"], rec["stt"]
        # Cấp cứu chỉ gồm ca cấp cứu THẬT. Bản đầu bật cờ này cho MỌI ca nội trú
        # nên card "ca cấp cứu trong ngày" của M01 ra 31/50 — không bệnh viện nào
        # có 62% lượt khám là cấp cứu, và con số đó làm hỏng luôn ý nghĩa của card.
        cap_cuu = kb in ("CHO_CAPCUU", "CAPCUU_DANGKHAM", "NOITRU_DANG")
        # Khoa khám SUY TỪ TUỔI/GIỚI (xem `khoa_kham_hop_le`): trẻ dưới 16 vào Nhi,
        # người lớn vào Khám bệnh / Tim mạch, sản phụ có thêm khoa Sản.
        khoa = EMERGENCY_DEPT if cap_cuu else rng.choice(khoa_kham_hop_le(p))
        # Ca chờ cấp cứu CHƯA phân công: bác sĩ để rỗng — đó chính là điều kiện
        # lọc của /emergency-unassigned, để chuỗi rỗng thay vì NULL là hỏng.
        # Bác sĩ khám lấy TRONG KHOA đó — mượn bác sĩ khoa khác là dữ liệu soi ra
        # ngay được (bản trước bốc trong cả 20 bác sĩ nên 320/387 lượt lệch khoa).
        bs = None if kb == "CHO_CAPCUU" else rng.choice(bs_theo_khoa[khoa])

        # Ca CÒN DỞ DANG (đang chờ / đang khám) phải đăng ký NGAY TRƯỚC mốc neo,
        # vì loader tịnh tiến ANCHOR_NOW về đúng lúc chạy: đăng ký lúc 6h sáng thì
        # sau khi nạp, "chờ khám TB" hiện 216 phút. Ca đã xong thì rải cả buổi
        # sáng cho tự nhiên.
        dang_do = kb in ("CHO_KHAM", "CHO_CAPCUU", "CAPCUU_DANGKHAM", "DANG_KHAM",
                         "XN_DANG_CHO")
        t0 = (ANCHOR_NOW - timedelta(minutes=rng.randint(18, 70))) if dang_do \
            else at(ANCHOR, rng.randint(6, 10), rng.choice([5, 15, 25, 35, 45, 55]))
        moc = {"time_dang_ky_kham": t0}
        tt_kham, tt_xn, tt_tt, ylenh, nhap_vien = KT_CHO, XN_KHONG, TT_CHUA_UNG, YL_CHUA, False

        if kb in ("CHO_KHAM", "CHO_CAPCUU"):
            pass                                   # chỉ có mốc đăng ký
        else:
            # +18..55 phút NHƯNG KHÔNG QUÁ "bây giờ": lượt còn dở dang đăng ký sát
            # mốc neo (t0 = ANCHOR_NOW − 18..70 phút), cộng thêm 55 phút thì mốc bắt
            # đầu khám vượt qua hiện tại — đo được 2 lượt "bắt đầu khám lúc 12:32"
            # trong khi đồng hồ của bộ dữ liệu là 12:00.
            cho_toi_da = max(1, int((ANCHOR_NOW - t0).total_seconds() // 60))
            moc["time_bat_dau_kham"] = t0 + timedelta(
                minutes=min(rng.randint(18, 55), cho_toi_da))
            tt_kham, tt_tt = KT_DANG_KHAM, TT_DA_UNG

        if kb in ("CAPCUU_DANGKHAM", "DANG_KHAM"):
            pass
        elif kb == "XONG_KHONG_CLS":
            tt_kham, tt_xn, tt_tt, ylenh = KT_XONG, XN_KHONG, TT_DA_TT, YL_DA_XUAT
            t = moc["time_bat_dau_kham"]
            for c, d in (("time_ra_ylenh", 12), ("time_thanh_toan", 8),
                         ("time_xuat_thuoc", 6), ("time_hoan_thanh", 4)):
                t += timedelta(minutes=d)
                moc[c] = t
        elif kb in KB_CO_XN or kb == "CO_CDHA":
            moc["time_chi_dinh_cls"] = moc["time_bat_dau_kham"] + timedelta(minutes=rng.randint(5, 20))

        # ── Xét nghiệm: sinh TỪ lượt khám của chính bệnh nhân này ─────────────
        if kb in KB_CO_XN:
            # 3 bậc dở dang của XN_DANG_CHO phủ đủ TT_XN_CD · LM · TH.
            bac = ["TT_XN_CD", "TT_XN_LM", "TT_XN_TH"][(stt - 1) % 3] if kb == "XN_DANG_CHO" else "TT_XN_KQ"
            # BN thứ nhất của XN_DA_TRA mang kết quả CRITICAL, thứ hai BẤT THƯỜNG,
            # thứ ba bình thường — ba nhánh hiển thị của M03 đều có dữ liệu.
            ep = {"XN_DA_TRA": ["crit", "abn", "binh_thuong"][(stt - 1) % 3]}.get(kb, "binh_thuong")
            n_xn = 3 if kb in ("XN_DANG_CHO", "XN_DA_TRA") else 2
            chon = rng.sample([x[0] for x in XET_NGHIEM], n_xn)
            # Ép CRITICAL thì XN đầu tiên BẮT BUỘC phải là loại CÓ ngưỡng critical
            # (dim_nguong_critical chỉ phủ 4/10 chỉ số). Bốc ngẫu nhiên rồi mới ép
            # giá trị thì 6/10 lần rơi vào chỉ số không có ngưỡng, `is_critical`
            # lặng lẽ về false và widget critical-values của M03 rỗng.
            if ep == "crit":
                chon[0] = rng.choice([c[0] for c in NGUONG_CRITICAL])
            rows_xn = []
            for j, ma_xn in enumerate(chon):
                xn_id += 1
                rows_xn.append(_row_xn(rng, xn_id, p, ma_xn, bs or rng.choice(bs_kham), khoa,
                                       bac, ep if j == 0 else "binh_thuong",
                                       moc["time_chi_dinh_cls"]))
            kq_xn.extend(rows_xn)

            # BẬC CỦA LƯỢT KHÁM = BẬC THẤP NHẤT trong các phiếu của chính nó.
            #
            # `bac` ở trên mới là DỰ ĐỊNH; `_row_xn` có thể tụt bậc từng phiếu khi
            # mốc của nó chưa tới (xem chú thích "CHỈ GHI NHẬN CÁI ĐÃ XẢY RA" trong
            # đó), nên phải đọc lại bậc THẬT từ các dòng vừa sinh.
            #
            # Lấy bậc THẤP NHẤT vì phòng khám chỉ đọc được kết luận khi phiếu CUỐI
            # CÙNG về: một lượt 3 phiếu mà 2 phiếu đã trả, phiếu Vi sinh còn đang ủ
            # thì bác sĩ vẫn đang chờ. Lấy bậc cao nhất sẽ dựng lại đúng cái sai vừa
            # gỡ — `trang_thai_xn_id` của M01 khai "đã trả kết quả" trong khi
            # `fact_ket_qua_xn` mà M03 đọc thì chưa.
            BAC_XN = ("TT_XN_CD", "TT_XN_LM", "TT_XN_TH", "TT_XN_KQ")
            bac = min((r["ma_trang_thai_cls"] for r in rows_xn), key=BAC_XN.index)
            tt_xn = {"TT_XN_CD": 1, "TT_XN_LM": 2, "TT_XN_TH": 3}.get(bac, XN_TRA_KQ)

            # Mốc CLS trên lượt khám lấy TỪ CHÍNH CÁC PHIẾU, không cộng offset cố
            # định (+8/+20/+25 phút) như bản trước. Cộng offset thì lượt khám khai
            # "trả kết quả xét nghiệm lúc 9h53" trong khi phiếu Vi sinh của nó ghi
            # 33 giờ sau — hai bảng nói hai chuyện khác nhau về cùng một sự việc, mà
            # `time_tra_ket_qua_xn` lại đúng là cột M01 dùng để kết thúc lượt khám.
            #
            # Chỉ đặt mốc khi MỌI phiếu đã qua bậc đó, và lấy mốc MUỘN NHẤT — cùng
            # một lập luận "chờ phiếu cuối cùng" với bậc ở trên.
            for cot, cot_xn in (("time_lay_mau", "t_lay_mau"),
                                ("time_chay_may_xn", "t_thuc_hien"),
                                ("time_tra_ket_qua_xn", "t_tra_kq")):
                vs = [r[cot_xn] for r in rows_xn if r[cot_xn]]
                if len(vs) == len(rows_xn):
                    moc[cot] = datetime.fromisoformat(max(vs))

        # ── Chẩn đoán hình ảnh ───────────────────────────────────────────────
        if kb == "CO_CDHA" or (kb in KB_CO_MO and stt % 2 == 0):
            ha_id += 1
            # BN đầu của CO_CDHA để CHƯA ĐỌC (hàng chờ CĐHA), còn lại đã trả.
            buoc = KE_HOACH_CDHA[(ha_id - 1) % len(KE_HOACH_CDHA)][1]
            cdha.append(_row_cdha(rng, ha_id, p, rng.choice(bs_kham), khoa, buoc,
                                  moc.get("time_chi_dinh_cls", t0)))

        if kb in ("XN_DA_TRA", "CO_CDHA"):
            # ĐÓNG LƯỢT LÀ MỘT CHUỖI SỰ KIỆN, KHÔNG PHẢI MỘT CÁI NHÃN: ra y lệnh →
            # thanh toán → xuất thuốc → hoàn thành. Bản trước gán thẳng cả 4 mốc và
            # cả 3 trạng thái cuối, nên lượt nào có CLS trả muộn thì `time_hoan_thanh`
            # rơi qua ANCHOR_NOW — đo được 9 lượt "đã đóng" vào chiều ngày neo, tức
            # sau khi loader tịnh tiến là lượt khám đóng vào lúc chưa tới.
            #
            # Nay đi từng bước và DỪNG ở bước đầu tiên vượt "bây giờ"; trạng thái chỉ
            # nhích đúng tới bậc đã đạt. Lượt dừng giữa chừng là lượt CÓ THẬT trong
            # bệnh viện — bệnh nhân đã cầm đơn nhưng chưa đóng hồ sơ — và đó cũng
            # chính là ô "Kê đơn" của widget Dòng chảy bệnh nhân, ô mà bộ seed cũ
            # không bao giờ có số vì mọi lượt 'Đã xuất thuốc' đều đã đóng cùng lúc.
            t = max(x for x in moc.values() if x)
            for c, d, dat in (("time_ra_ylenh", 10, "ylenh_ra"),
                              ("time_thanh_toan", 8, "da_tt"),
                              ("time_xuat_thuoc", 6, "ylenh_xuat"),
                              ("time_hoan_thanh", 4, "xong")):
                t += timedelta(minutes=d)
                if t > ANCHOR_NOW:
                    break
                moc[c] = t
                if dat == "ylenh_ra":
                    ylenh = YL_DA_RA
                elif dat == "da_tt":
                    tt_tt = TT_DA_TT
                elif dat == "ylenh_xuat":
                    ylenh = YL_DA_XUAT
                else:
                    tt_kham = KT_XONG
            # "Đã duyệt KQ" chỉ có nghĩa khi kết quả ĐÃ VỀ. Lượt còn phiếu đang chạy
            # mà khai đã duyệt là dựng lại đúng cái sai vừa gỡ ở khối XN bên trên.
            if kb == "XN_DA_TRA" and (stt - 1) % 3 == 2 and tt_xn == XN_TRA_KQ:
                tt_xn = XN_DUYET      # phủ nốt trạng thái 5 "Đã duyệt KQ"

        # ── Nội trú: chỉ bệnh nhân ĐÃ có lượt khám mới được nhập viện ────────
        if kb in KB_NOI_TRU:
            nhap_vien, tt_tt = True, TT_DA_TT
            # Lượt khám kết thúc SAU mốc muộn nhất đang có, không phải sau mốc bắt
            # đầu khám: ca nội trú có xét nghiệm trả lúc 11h mà "hoàn thành" lúc
            # 9h40 là mốc đi lùi — 26 lượt của bản trước dính đúng lỗi này.
            #
            # …nhưng cũng KHÔNG được vượt "bây giờ". Bệnh nhân đã có lệnh nhập viện
            # mà thủ tục ngoại trú chưa đóng xong là chuyện có thật; khai đóng lúc
            # 13h trong khi đồng hồ của bộ dữ liệu là 12h thì không.
            xong = max(x for x in moc.values() if x) + timedelta(minutes=40)
            if xong <= ANCHOR_NOW:
                moc["time_hoan_thanh"], tt_kham = xong, KT_XONG
            luot_id += 1
            con_nam = kb != "RA_VIEN"
            vao = at(ANCHOR - timedelta(days=rng.randint(1, 12)), rng.randint(7, 20), 0)
            # Khoa nội trú suy từ hồ sơ bệnh nhân; trong các khoa hợp lệ thì ưu tiên
            # khoa CÒN NHIỀU GIƯỜNG TRỐNG nhất để công suất trải đều thay vì dồn một chỗ.
            ung_vien = [k for k in khoa_noi_tru_hop_le(p, cap_cuu) if bed_pool.get(k)]
            if not ung_vien:
                raise SystemExit(f"Hết giường đúng chuyên khoa cho {p['ma_benh_nhan']}")
            con_trong = max(len(bed_pool[k]) for k in ung_vien)
            ward = rng.choice([k for k in ung_vien if len(bed_pool[k]) == con_trong])
            giuong = bed_pool[ward].pop()
            ra = None if con_nam else vao + timedelta(days=rng.randint(2, 8))
            # RA VIỆN PHẢI ĐÃ XẢY RA. `vao` lùi 1–12 ngày còn đợt nằm 2–8 ngày, nên
            # tổng có thể vượt qua mốc neo: đo được 2 đợt ghi ngày ra viện 28/07 và
            # 30/07 trong khi "bây giờ" của bộ dữ liệu là 27/07 12:00. Kéo theo cả
            # sự kiện giải phóng giường và dòng thu ngân của chính đợt đó, vì cả hai
            # đều đọc `ra` — nên vá ở đây là vá xong cả ba bảng.
            #
            # Còn chỗ giữa lúc vào và "bây giờ" thì rút ngắn đợt nằm cho vừa; không
            # còn chỗ (vào viện quá sát mốc neo) thì đợt này đơn giản là CHƯA ra viện.
            if ra and ra > ANCHOR_NOW:
                toi_da = (ANCHOR_NOW - vao).days
                if toi_da >= 2:
                    ra = vao + timedelta(days=rng.randint(2, min(8, toi_da)))
                else:
                    ra, con_nam = None, True
            # Đợt CÒN NẰM thì số ngày điều trị đếm tới "bây giờ", không tới cuối ngày
            # neo: 23:59 là 12 tiếng chưa xảy ra được cộng vào mọi đợt đang nằm.
            moc_cuoi = ra or ANCHOR_NOW
            so_ngay = round((moc_cuoi - vao).total_seconds() / 86400, 2)
            if con_nam:
                giuong_dang_dung.add(giuong)
            dieu_tri.append({
                "luot_dieu_tri_id": luot_id, "ma_benh_nhan": p["ma_benh_nhan"],
                # Bác sĩ điều trị phải là bác sĩ CỦA KHOA đang nằm — bản trước bốc
                # trong cả 20 bác sĩ nên 18/26 đợt do bác sĩ khoa khác phụ trách,
                # kể cả bác sĩ phòng Khám bệnh "điều trị nội trú" ở Nội tổng hợp.
                "ma_phong_ban": ward, "ma_bac_si_dt": rng.choice(bs_theo_khoa[ward]),
                "ma_giuong_benh": giuong, "time_nhap_vien_dt": iso(vao),
                "trang_thai": TT_DANG_DT if con_nam else TT_XUAT_VIEN,
                "time_ra_vien": iso(ra), "so_ngay_dt": so_ngay,
                # Nguy kịch chỉ bật cho ca CÒN NẰM — ca đã ra viện mà "nguy kịch"
                # là mâu thuẫn nội tại, đúng loại lỗi bộ seed cũ hay có.
                "is_nguy_kich": b(con_nam and kb == "NOITRU_DANG" and stt % 8 == 1),
            })
            ev_id += 1
            su_kien.append({
                "thay_doi_giuong_id": ev_id, "luot_dieu_tri_id": luot_id,
                "ma_benh_nhan": p["ma_benh_nhan"], "loai_su_kien_giuong_id": SK_GAN,
                "ma_phong_ban": ward, "ma_giuong_benh": giuong,
                "time_bat_dau_nam": iso(vao), "time_ket_thuc_nam": iso(ra),
                "so_ngay_dt": so_ngay, "reason": "Nhập viện nội trú",
            })
            # Sự kiện ĐỔI GIƯỜNG và GIẢI PHÓNG — phủ nốt 2/3 loại sự kiện còn lại.
            #
            # `ra is not None` LÀ ĐIỀU KIỆN BẮT BUỘC, không phải phòng xa. Phép kẹp
            # ngày ra viện ở trên có thể biến một đợt `RA_VIEN` thành "còn nằm" khi
            # không còn chỗ giữa lúc vào và `ANCHOR_NOW` — lúc đó KHÔNG CÓ cuộc ra
            # viện nào, nên cũng không được có sự kiện giải phóng giường. Thiếu vế
            # này thì `iso(None)` cho ra chuỗi rỗng ở `time_bat_dau_nam`, mà hợp đồng
            # ingest khai cột đó BẮT BUỘC (`schemas.py`: `time_bat_dau_nam: str`) —
            # loader dừng giữa chừng với "Input should be a valid string". Đã xảy ra
            # đúng như vậy ở lần nạp thử 04/08/2026, dòng 27 (`770026`).
            if kb == "RA_VIEN" and ra is not None:
                ev_id += 1
                su_kien.append({
                    "thay_doi_giuong_id": ev_id, "luot_dieu_tri_id": luot_id,
                    "ma_benh_nhan": p["ma_benh_nhan"], "loai_su_kien_giuong_id": SK_GIAI_PHONG,
                    "ma_phong_ban": ward, "ma_giuong_benh": giuong,
                    "time_bat_dau_nam": iso(ra), "time_ket_thuc_nam": iso(ra),
                    "so_ngay_dt": 0.0, "reason": "Ra viện",
                })
            # Đổi giường vào NGÀY THỨ HAI của đợt — chỉ ghi khi ngày đó ĐÃ TỚI.
            # Đợt nhập viện chiều hôm qua thì "hôm sau" rơi vào chiều nay: đo được
            # một sự kiện đổi giường ghi 27/07 18:00 trong khi đồng hồ là 12:00.
            # Chưa xảy ra thì KHÔNG ghi dòng nào, chứ không ghi rồi hẹn giờ.
            elif kb == "NOITRU_DANG" and stt % 4 == 0 and vao + timedelta(days=1) <= ANCHOR_NOW:
                ev_id += 1
                su_kien.append({
                    "thay_doi_giuong_id": ev_id, "luot_dieu_tri_id": luot_id,
                    "ma_benh_nhan": p["ma_benh_nhan"], "loai_su_kien_giuong_id": SK_DOI,
                    "ma_phong_ban": ward, "ma_giuong_benh": giuong,
                    "time_bat_dau_nam": iso(vao + timedelta(days=1)), "time_ket_thuc_nam": "",
                    "so_ngay_dt": so_ngay, "reason": rng.choice(LY_DO_DOI),
                })

            # ── Phẫu thuật: gắn với ĐÚNG đợt nội trú này ─────────────────────
            if kb in KB_CO_MO:
                ca_mo.append(_row_mo(rng, lich, len(ca_mo) + 1, p, ward, kb, stt, vao,
                                     bs_pt, bs_gm, dd, ktv))

        kcb.append(_row_kcb(stt, p, khoa, bs, tt_kham, tt_xn, tt_tt, ylenh,
                            cap_cuu, nhap_vien, moc, ANCHOR))

    return {"kcb": kcb, "dieu_tri": dieu_tri, "su_kien": su_kien, "kq_xn": kq_xn,
            "cdha": cdha, "ca_mo": ca_mo, "giuong_dang_dung": giuong_dang_dung}


def _beds():
    """50 giường, kèm khoa — dựng ở đây vì cả `dim_giuong_benh` lẫn `fact_dieu_tri`
    đều cần biết giường thuộc khoa nào, mà `dim_giuong_benh` không có cột khoa."""
    out, i = [], 0
    for ward, n in WARD_BEDS:
        so_khoa = int(ward[2:])
        for k in range(n):
            i += 1
            out.append({"ma": f"G{i:03d}", "buong": f"P{so_khoa}{k // 4 + 1:02d}",
                        "ward": ward,
                        "loai": "Hồi sức" if ward == "PB001" else
                                ("Dịch vụ" if k % 4 == 3 else "Thường")})
    return out


def _row_xn(rng, i, p, ma_xn, bs, khoa, bac, ep, t_cd):
    """1 kết quả xét nghiệm. `bac` = trạng thái dừng lại; `ep` = ép giá trị bất
    thường / critical để 3 nhánh hiển thị của M03 đều có dữ liệu."""
    meta = next(x for x in XET_NGHIEM if x[0] == ma_xn)
    _, _, nhom, don_vi, lo, hi = meta
    crit = next((c for c in NGUONG_CRITICAL if c[0] == ma_xn), None)
    c_lo, c_hi = (crit[1], crit[2]) if crit else (None, None)
    chuan = next(n[2] for n in NHOM_XN if n[0] == nhom)

    t_lm = t_cd + timedelta(minutes=rng.randint(5, 15)) if bac != "TT_XN_CD" else None
    t_th = t_lm + timedelta(minutes=rng.randint(10, 30)) if bac in ("TT_XN_TH", "TT_XN_KQ") else None
    t_kq = t_th + timedelta(minutes=rng.randint(15, max(20, int(chuan * 0.7)))) if bac == "TT_XN_KQ" else None

    # ── CHỈ GHI NHẬN CÁI ĐÃ XẢY RA ───────────────────────────────────────────
    # Bậc dừng lại KHÔNG do `bac` quyết định một mình, mà do mốc nào đã tới trước
    # `ANCHOR_NOW` ("bây giờ" của bộ dữ liệu). Mốc nào vượt qua thì XOÁ, và trạng
    # thái tụt về đúng bậc cuối cùng thật sự đạt được.
    #
    # VÌ SAO CẦN. `chuan` là biên trên của TAT ngẫu nhiên ở dòng trên. Vi sinh có
    # chuẩn 2880 phút (48 giờ) nên biên đó là 2016 phút = 33,6 giờ — mẫu chỉ định
    # buổi sáng ngày neo trả kết quả sang HÔM SAU. Bản trước không kiểm, nên 16 ô
    # `t_tra_kq` vượt ANCHOR_NOW, 6 trong đó vượt hẳn sang 28/07: phá đúng quy ước
    # "mọi mốc thời gian nằm trong [ANCHOR-29, ANCHOR]" ghi ở đầu file này.
    #
    # HẬU QUẢ ĐÃ ĐO TRÊN .60 (04/08/2026, lúc 11:07): phễu "Trạng thái mẫu" báo 61
    # ca trả kết quả trong khi thực tế mới 51 — 10 mẫu Vi sinh mang trạng thái
    # `TT_XN_KQ` kèm giá trị 'Âm tính' mà giờ trả kết quả còn cách 29 tiếng nữa.
    # Bậc "Đang thực hiện" vì thế báo 3 thay vì 13. Không màn hình nào nhìn ra:
    # bản ghi tự nhận đã xong, và phễu chỉ hỏi "cột có giá trị chưa".
    #
    # Đây LÀ luật mà bộ sinh ca mổ đã theo từ đầu (`_xep_ca_mo`: "Ca của NGÀY NEO
    # phải KẾT THÚC TRƯỚC ANCHOR_NOW"); nhánh cận lâm sàng chỉ là chưa áp.
    #
    # Xoá theo THỨ TỰ NGƯỢC vòng đời: mốc sau rụng trước, vì mốc trước vượt
    # ANCHOR_NOW thì mốc sau chắc chắn cũng vượt.
    if t_kq and t_kq > ANCHOR_NOW:
        t_kq, bac = None, "TT_XN_TH"
    if t_th and t_th > ANCHOR_NOW:
        t_th, bac = None, "TT_XN_LM"
    if t_lm and t_lm > ANCHOR_NOW:
        t_lm, bac = None, "TT_XN_CD"

    # Khối dưới đọc `bac` SAU khi đã tụt bậc, nên mẫu chưa trả kết quả tự động
    # không có `gia_tri_*`; `tat_phut` và `date_key_tra_kq` cũng rỗng theo `t_kq`.
    gia_tri, text, is_crit, is_abn = "", "", False, False
    if bac == "TT_XN_KQ":
        if ma_xn in XN_DINH_TINH:                    # XN định tính: chỉ có text
            text = "Âm tính" if ep == "binh_thuong" else "Dương tính"
            is_abn = ep != "binh_thuong"
        else:
            if ep == "crit" and c_hi is not None:
                v = round(c_hi * rng.uniform(1.05, 1.4), 2); is_crit = is_abn = True
            elif ep == "crit" and c_lo is not None:
                v = round(c_lo * rng.uniform(0.6, 0.9), 2); is_crit = is_abn = True
            elif ep == "abn":
                v = round(hi * rng.uniform(1.05, 1.3), 2); is_abn = True
            else:
                v = round(rng.uniform(lo, hi), 2)
            gia_tri = v
    return {
        "id_kq_xn": i, "ma_benh_nhan": p["ma_benh_nhan"], "ma_xn": ma_xn,
        "ma_bs_dieu_tri": bs, "ma_khoa_cd": khoa, "ma_trang_thai_cls": bac,
        "date_key_chi_dinh": dkey(t_cd.date()), "date_key_tra_kq": dkey(t_kq.date()) if t_kq else "",
        "ma_mau": f"MAU{t_cd.strftime('%Y%m%d')}{i:04d}",
        "ma_phieu_cd": f"PCD{t_cd.strftime('%Y%m%d')}{i:04d}",
        "gia_tri_so": gia_tri, "gia_tri_text": text,
        "don_vi": don_vi or "", "ref_low": "" if lo is None else lo, "ref_high": "" if hi is None else hi,
        "critical_low": "" if c_lo is None else c_lo, "critical_high": "" if c_hi is None else c_hi,
        "is_critical": b(is_crit), "is_abnormal": b(is_abn),
        "t_chi_dinh": iso(t_cd), "t_lay_mau": iso(t_lm), "t_thuc_hien": iso(t_th),
        "t_tra_kq": iso(t_kq),
        # TAT tính RA từ hai mốc, không điền tay — điền tay là mở đường cho dòng
        # "TAT 30 phút" mà hai mốc cách nhau 3 tiếng.
        "tat_phut": int((t_kq - t_lm).total_seconds() // 60) if t_kq else "",
    }


# KẾ HOẠCH CĐHA — (modality, bậc) LIỆT KÊ TAY, không dùng số học modulo.
#
# Bản trước xoay modality theo `i % 3` và bậc cũng theo `i % 3`: hai vòng CÙNG
# CHU KỲ nên khoá pha nhau vĩnh viễn — CT luôn rơi đúng vào bậc "chưa chụp", và
# card "TAT CT thường" của M03 ra 0 dù bộ kiểm báo đủ cả 3 modality lẫn cả 3 bậc.
# Đủ theo từng chiều RIÊNG LẺ không có nghĩa là đủ theo TỔ HỢP, mà giao diện thì
# đọc theo tổ hợp (TAT của MỘT modality = ca của modality đó ở bậc đã trả KQ).
#
# Liệt kê tay thì mỗi modality chắc chắn có cả ca đã trả (tính được TAT) lẫn ca
# còn chờ (hàng chờ khác 0).
KE_HOACH_CDHA = [
    ("MOD_CT", "KQ"), ("MOD_CT", "CD"), ("MOD_MRI", "KQ"), ("MOD_XQ", "KQ"),
    ("MOD_XQ", "TH"), ("MOD_MRI", "CD"), ("MOD_CT", "KQ"), ("MOD_MRI", "TH"),
]


def _row_cdha(rng, i, p, bs, khoa, buoc, t_cd):
    """`buoc` = bậc dừng lại: CD (mới chỉ định) · TH (đang chụp) · KQ (đã trả).

    Phải phủ ĐỦ BA bậc. Bản đầu chỉ sinh TH và KQ nên `TT_HA_CD` vắng mặt, và
    card "Hàng chờ CĐHA" của M03 hiện 0 — hàng chờ ĐÚNG LÀ tập ca ở bậc CD.
    """
    # Xoay vòng theo MODALITY thay vì bốc ngẫu nhiên trong 7 dịch vụ: bộ CĐHA chỉ
    # có ~8 dòng, mà MRI chiếm 2/7 dịch vụ nên bốc ngẫu nhiên thì nó vắng mặt
    # thường xuyên — lúc đó card "MRI" của M03 rỗng và không ai biết vì sao.
    mod_muon = KE_HOACH_CDHA[(i - 1) % len(KE_HOACH_CDHA)][0]
    dv, ten, mod, chuan = rng.choice([x for x in DICH_VU_CDHA if x[2] == mod_muon])
    t_th = t_cd + timedelta(minutes=rng.randint(10, 40)) if buoc in ("TH", "KQ") else None
    t_kq = t_th + timedelta(minutes=rng.randint(15, chuan)) if buoc == "KQ" else None

    # CHỈ GHI NHẬN CÁI ĐÃ XẢY RA — cùng luật với `_row_xn`, xem chú thích dài ở đó.
    # Ở đây biên trên là `chuan` của từng DỊCH VỤ (MRI 120 phút là dài nhất) nên độ
    # vượt nhỏ hơn nhánh xét nghiệm, nhưng bản chất lỗi giống hệt: cộng một khoảng
    # ngẫu nhiên vào mốc bắt đầu rồi không kiểm kết quả có tới hay chưa. Đo được 2 ca
    # chụp và 2 ca trả kết quả rơi qua ANCHOR_NOW.
    if t_kq and t_kq > ANCHOR_NOW:
        t_kq, buoc = None, "TH"
    if t_th and t_th > ANCHOR_NOW:
        t_th, buoc = None, "CD"
    return {
        "id_cdha": i, "ma_benh_nhan": p["ma_benh_nhan"], "ma_dv_cdha": dv,
        "ma_modality": mod, "ma_bs_doc": bs, "ma_khoa_cd": khoa,
        "ma_trang_thai": {"CD": "TT_HA_CD", "TH": "TT_HA_TH", "KQ": "TT_HA_KQ"}[buoc],
        "date_key_chi_dinh": dkey(t_cd.date()), "date_key_tra_kq": dkey(t_kq.date()) if t_kq else "",
        "ma_phieu_cd": f"PCD{t_cd.strftime('%Y%m%d')}{i:04d}",
        "accession_number": f"ACC{t_cd.strftime('%Y%m%d')}{i:05d}",
        "t_chi_dinh": iso(t_cd), "t_thuc_hien": iso(t_th), "t_tra_kq": iso(t_kq),
        "tat_phut": int((t_kq - t_cd).total_seconds() // 60) if t_kq else "",
    }


# ── Lịch phòng mổ: một người / một phòng KHÔNG ở hai chỗ cùng lúc ────────────
# Bản trước bốc từng vai trò bằng `rng.choice` độc lập, nên có ca mà bác sĩ mổ
# chính CŨNG LÀ phụ mổ 1, phụ mê 1 trùng phụ mê 2 trùng điều dưỡng dụng cụ — kíp
# 7 người thực chất chỉ 4 người. Giờ mổ cũng bốc độc lập nên hai ca cùng phòng
# OR_02 chồng giờ nhau, và một điều dưỡng có mặt ở hai phòng cùng lúc.
#
# Sổ lịch dưới đây giữ khoảng BẬN của từng phòng và từng người, rồi mọi ca mổ đều
# phải xin qua nó. Ràng buộc "không ở hai chỗ cùng lúc" nhờ vậy là hệ quả của cấu
# trúc, không phải của may rủi.
GIO_MO = [7, 8, 9, 10, 11, 13, 15]      # khung giờ bắt đầu ca mổ phiên


class LichMo:
    def __init__(self):
        self._ban: dict[str, list[tuple[datetime, datetime]]] = {}

    def ranh(self, ma: str, t1: datetime, t2: datetime) -> bool:
        return all(t2 <= a or t1 >= b for a, b in self._ban.get(ma, ()))

    def dat(self, ma: str, t1: datetime, t2: datetime) -> None:
        self._ban.setdefault(ma, []).append((t1, t2))

    def chon(self, rng, ds: list[str], n: int, t1: datetime, t2: datetime):
        """`n` phòng/người RỜI NHAU và đều rảnh trong [t1, t2) — None nếu không đủ."""
        co = [x for x in ds if self.ranh(x, t1, t2)]
        return rng.sample(co, n) if len(co) >= n else None


def _kip_mo(rng, lich, t1, t2, bs_pt, bs_gm, dd, ktv):
    """Phòng mổ + kíp 7 người RỜI NHAU, đều rảnh trong [t1, t2). None nếu kẹt.

    Đặt chỗ NGAY khi chọn được: hàm này là nơi DUY NHẤT ghi vào sổ lịch, nên
    không có đường nào cấp cùng một người cho hai ca.
    """
    phong = lich.chon(rng, [ma for ma, _ in PHONG_MO], 1, t1, t2)
    mo = lich.chon(rng, bs_pt, 2, t1, t2)        # PTV chính + phụ mổ 1
    gm = lich.chon(rng, bs_gm, 1, t1, t2)
    dds = lich.chon(rng, dd, 3, t1, t2)          # phụ mê 1 · 2 + điều dưỡng dụng cụ
    kt = lich.chon(rng, ktv, 1, t1, t2)          # phụ mổ 2
    if not all((phong, mo, gm, dds, kt)):
        return None
    for x in phong + mo + gm + dds + kt:
        lich.dat(x, t1, t2)
    return {"ma_phong_mo": phong[0], "bac_si_pt": mo[0], "phu_mo_1": mo[1],
            "phu_mo_2": kt[0], "bac_si_gay_me": gm[0], "phu_me_1": dds[0],
            "phu_me_2": dds[1], "dieu_duong": dds[2]}


def _xep_ca_mo(rng, lich, ngay_ung_vien, keo_dai, kip_pool):
    """Tìm (giờ bắt đầu, kíp) đầu tiên còn trống trong các ngày ứng viên.

    Ca của NGÀY NEO phải KẾT THÚC TRƯỚC `ANCHOR_NOW`: một ca đã đóng lúc 15h
    trong khi "bây giờ" của bộ dữ liệu là 12h là ca mổ ở tương lai — sau khi
    loader tịnh tiến mốc neo về lúc chạy, nó thành ca mổ của chiều nay chưa xảy ra.
    """
    for ng in ngay_ung_vien:
        for gio in GIO_MO:
            t1 = at(ng, gio, 0)
            if ng >= ANCHOR and t1 + keo_dai > ANCHOR_NOW:
                continue
            kip = _kip_mo(rng, lich, t1, t1 + keo_dai, *kip_pool)
            if kip:
                return t1, kip
    raise SystemExit(f"Không xếp nổi ca mổ trong {ngay_ung_vien} — hết phòng/kíp")


# Tai biến & tử vong: PHỦ ĐỦ MÃ, không bốc theo tỷ lệ. 3 ca tai biến → mã 1·2·3,
# 2 ca tử vong → mã 1·2. Bốc theo tỷ lệ trên 13 ca thì mã hiếm gần như chắc chắn
# vắng mặt, và màn hình không có cách nào phân biệt "không có ca nào" với "join sai".
def _row_mo(rng, lich, i, p, ward, kb, stt, vao_vien, bs_pt, bs_gm, dd, ktv):
    # Dịch vụ mổ SUY TỪ KHOA — xem PT_THEO_KHOA. Khoa lại suy từ tuổi/giới bệnh
    # nhân, nên "mổ lấy thai cho bệnh nhân nam" không còn dựng được nữa.
    ma_dv = rng.choice(PT_THEO_KHOA[ward])
    ten_dv, chuan = DICH_VU_PT_MAP[ma_dv]
    dang_mo = kb == "NOITRU_DANG_MO"
    keo_dai = timedelta(minutes=max(20, int(rng.gauss(chuan, chuan * 0.2))))
    kip_pool = (bs_pt, bs_gm, dd, ktv)
    if dang_mo:
        # Ca CHƯA ĐÓNG: giờ bắt đầu bị mốc neo ghim chặt, không trượt sang khung
        # khác được. Giữ chỗ tới ANCHOR_NOW + `chuan` để phòng và kíp của ca này
        # không bị ca khác mượn mất trong lúc nó còn đang mổ.
        for lui in range(25, 145, 15):
            bat_dau = ANCHOR_NOW - timedelta(minutes=lui)
            kip = _kip_mo(rng, lich, bat_dau,
                          ANCHOR_NOW + timedelta(minutes=chuan), *kip_pool)
            if kip:
                break
        else:
            raise SystemExit("Không xếp nổi ca ĐANG MỔ — hết phòng/kíp quanh mốc neo")
    else:
        # Ca mổ phải nằm SAU giờ nhập viện và TRONG ngày làm việc. Không để ca
        # vắt qua nửa đêm: `ngay_key` suy từ mốc bắt đầu, ca 22:41→00:39 làm
        # ngay_key lệch một ngày so với mốc kết thúc (bẫy #3 của m04).
        # Sớm nhất là NGÀY HÔM SAU khi nhập viện: bệnh nhân nhập lúc 20h mà mổ
        # lúc 8h cùng ngày là mốc đi lùi — và đó là lỗi bản đầu đã vấp.
        som_nhat = vao_vien.date() + timedelta(days=1)
        # Ca tai biến / tử vong BẮT BUỘC nằm trong NGÀY BÁO CÁO. Repository m04
        # neo mọi card theo ngày mới nhất có dữ liệu, nên ca tai biến rơi vào hôm
        # kia thì card "Tai biến" hiện 0 dù dữ liệu có — đúng cái nhầm lẫn "số 0
        # thật vs truy vấn hỏng" mà bộ seed này sinh ra để loại bỏ.
        ngay_mo = ANCHOR if kb in ("MO_TAI_BIEN", "MO_TU_VONG") \
            else max(som_nhat, ANCHOR - timedelta(days=rng.randint(0, 3)))
        ngay_mo = min(ngay_mo, ANCHOR)
        # Ngày dự phòng lùi dần về `som_nhat`: kẹt phòng/kíp thì lùi ngày mổ chứ
        # KHÔNG đẩy sang tương lai — mổ sau ngày neo là dữ liệu của ngày mai.
        # Ca TAI BIẾN / TỬ VONG không có ngày dự phòng: chúng phải nằm trong ngày
        # báo cáo, lùi một ngày là card của M04 rỗng. Hết chỗ thì dừng bộ sinh để
        # người sửa biết mà nới nhân lực, chứ không lặng lẽ ra bộ seed thiếu.
        ung_vien = [ngay_mo] if kb in ("MO_TAI_BIEN", "MO_TU_VONG") else \
            [ngay_mo] + [d for d in (ngay_mo - timedelta(days=k) for k in range(1, 5))
                         if d >= som_nhat]
        bat_dau, kip = _xep_ca_mo(rng, lich, ung_vien, keo_dai, kip_pool)
    ket_thuc = None if dang_mo else bat_dau + keo_dai
    tai_bien = {"MO_TAI_BIEN": ((stt - 1) % 3) + 1}.get(kb, 0)
    tu_vong = {"MO_TU_VONG": ((stt - 1) % 2) + 1}.get(kb, 0)
    if tu_vong:
        tai_bien = tai_bien or 1        # tử vong sau mổ luôn kèm một tai biến
    return {
        "ca_phau_thuat_id": f"PT{bat_dau.strftime('%Y%m%d')}-{i:03d}",
        "benh_nhan_ma": p["ma_benh_nhan"], "benh_nhan_ten": p["ten_benh_nhan"],
        "ma_phong_ban": ward,
        "ma_dich_vu": ma_dv, "ten_dich_vu": ten_dv,
        "phuong_phap_pttt": rng.choice(PP_THEO_DICH_VU[ma_dv]),
        "phuong_phap_vo_cam": rng.choice(VO_CAM_THEO_DICH_VU[ma_dv]),
        "time_bat_dau_phau_thuat": iso(bat_dau), "time_ket_thuc_phau_thuat": iso(ket_thuc),
        "time_tieu_chuan_phau_thuat": chuan,
        "ma_trang_thai_phong_mo": TT_DANG_MO if dang_mo else rng.choice([TT_VE_SINH, TT_SAN_SANG]),
        **kip,
        "ma_tt_tai_bien": tai_bien, "ma_tinh_trang_tv": tu_vong,
        "ngay_key": dkey(bat_dau.date()),
    }


# ── Lịch sử mỏng cho biểu đồ xu hướng ────────────────────────────────────────
def gen_lich_su(rng, dims, pop, bs_theo_khoa):
    """~4 lượt khám/ngày trong 89 ngày trước, TẤT CẢ đã đóng.

    Dùng LẠI chính 50 bệnh nhân (một người tái khám nhiều lần là chuyện thật) nên
    không phải phình `dim_benh_nhan` chỉ để vẽ được đường xu hướng. Mọi lượt đều
    ở trạng thái cuối: khối "đang dở dang" chỉ tồn tại ở ngày chốt, nếu không thì
    M01 đếm ra hàng trăm ca "đang chờ khám" từ ba tháng trước.
    """
    rows, bn = [], [r["bn"] for r in pop]
    for off in range(LICH_SU_NGAY, 0, -1):
        d = ANCHOR - timedelta(days=off)
        n = 2 if d.weekday() >= 5 else rng.randint(3, 6)      # cuối tuần ít ca
        for i in range(n):
            p = rng.choice(bn)
            t0 = at(d, rng.randint(7, 15), rng.choice([0, 10, 20, 30, 40, 50]))
            moc, t = {"time_dang_ky_kham": t0}, t0
            for c, dm in (("time_bat_dau_kham", 25), ("time_ra_ylenh", 20),
                          ("time_thanh_toan", 10), ("time_xuat_thuoc", 8),
                          ("time_hoan_thanh", 5)):
                t += timedelta(minutes=rng.randint(dm - 5, dm + 15))
                moc[c] = t
            # Khoa khám và bác sĩ theo ĐÚNG luật của lượt khám hôm nay: cùng một
            # bệnh nhân thì lần tái khám nào cũng phải rơi vào khoa hợp lệ với
            # tuổi/giới của họ, không thì biểu đồ 90 ngày đầy trẻ em khám tim mạch.
            khoa = rng.choice(khoa_kham_hop_le(p))
            rows.append(_row_kcb(i + 1, p, khoa,
                                 rng.choice(bs_theo_khoa[khoa]), KT_XONG, XN_KHONG,
                                 TT_DA_TT, YL_DA_XUAT, False, False, moc, d))
    return rows


def gen_lich_su_mo(rng, lich, pop, bs_pt, bs_gm, dd, ktv):
    """~1-2 ca mổ/ngày trong 30 ngày trước, tất cả đã đóng — cho xu hướng M04."""
    rows, bn = [], [r["bn"] for r in pop]
    for off in range(LICH_SU_MO_NGAY, 0, -1):
        d = ANCHOR - timedelta(days=off)
        if d.weekday() >= 5:
            continue                                   # mổ phiên không chạy cuối tuần
        for i in range(rng.randint(1, 2)):
            p = rng.choice(bn)
            # Khoa mổ suy từ HỒ SƠ BỆNH NHÂN rồi dịch vụ suy từ khoa — y hệt ca mổ
            # của đợt nội trú. Bản trước bốc cả hai độc lập nên lịch sử có "mổ lấy
            # thai" cho cụ bà 85 tuổi và cho bệnh nhân nam.
            khoa = rng.choice(khoa_noi_tru_hop_le(p))
            ma_dv = rng.choice(PT_THEO_KHOA[khoa])
            ten_dv, chuan = DICH_VU_PT_MAP[ma_dv]
            keo_dai = timedelta(minutes=max(20, int(rng.gauss(chuan, chuan * 0.2))))
            bat_dau, kip = _xep_ca_mo(rng, lich, [d], keo_dai, (bs_pt, bs_gm, dd, ktv))
            rows.append({
                # Tiền tố PTH (H = history): ca mổ LỊCH SỬ chỉ để vẽ đường xu
                # hướng, KHÔNG thuộc đợt nội trú nào đang mở. Phân biệt được bằng
                # mã thì bộ kiểm mới loại đúng chúng ra khỏi bất biến "giờ mổ ≥
                # giờ nhập viện" — bất biến đó chỉ đúng với ca của đợt hiện tại.
                "ca_phau_thuat_id": f"PTH{d.strftime('%Y%m%d')}-{i + 1:03d}",
                "benh_nhan_ma": p["ma_benh_nhan"], "benh_nhan_ten": p["ten_benh_nhan"],
                "ma_phong_ban": khoa,
                "ma_dich_vu": ma_dv, "ten_dich_vu": ten_dv,
                "phuong_phap_pttt": rng.choice(PP_THEO_DICH_VU[ma_dv]),
                "phuong_phap_vo_cam": rng.choice(VO_CAM_THEO_DICH_VU[ma_dv]),
                "time_bat_dau_phau_thuat": iso(bat_dau),
                "time_ket_thuc_phau_thuat": iso(bat_dau + keo_dai),
                "time_tieu_chuan_phau_thuat": chuan,
                "ma_trang_thai_phong_mo": rng.choice([TT_VE_SINH, TT_SAN_SANG]),
                **kip,
                "ma_tt_tai_bien": 0, "ma_tinh_trang_tv": 0,
                "ngay_key": dkey(d),
            })
    return rows


# ── Vật tư dùng theo ca mổ — DÙNG CHUNG MÃ với danh mục kho M07 ──────────────
VT_CHUNG = [("VT0404", 2, 5), ("VT0405", 4, 10), ("VT0406", 1, 2), ("VT0401", 2, 4)]
VT_THEO_PP = {"noi_soi": [("VT0410", 1, 1), ("VT0411", 2, 4)],
              "mo_mo": [("VT0408", 1, 2), ("VT0407", 2, 4)]}
VT_DAC_THU = {"DV_PT08": [("VT0412", 1, 1)]}     # thoát vị bẹn — lưới nhân tạo
VT_TEN = {m: t for m, t, _, _, _, _ in VTYT}
VT_DVT = {m: d for m, _, _, _, _, d in VTYT}


def gen_vat_tu(rng, ca_mo):
    """Vật tư là HỆ QUẢ của ca mổ, không bốc ngẫu nhiên: ca nội soi có bộ nội soi
    + trocar, ca mổ mở có dao mổ + chỉ khâu, thoát vị có lưới. Sửa tay thì giữ
    luật đó, không thì widget kiểm kê ra cảnh "mổ mở dùng trocar".

    Mỗi vật tư ĐÚNG MỘT DÒNG trong một ca (dùng nhiều lần thì cộng vào `so_luong`)
    ⇒ đếm "ca có dùng vật tư X" bằng count dòng, không phải count distinct.
    """
    rows = []
    for ca in ca_mo:
        noi_soi = "soi" in (ca["phuong_phap_pttt"] or "").lower()
        muc = list(VT_CHUNG) + VT_THEO_PP["noi_soi" if noi_soi else "mo_mo"] \
            + VT_DAC_THU.get(ca["ma_dich_vu"], [])
        gom = {}
        for ma, lo, hi in muc:
            gom[ma] = gom.get(ma, 0) + rng.randint(lo, hi)
        for i, (ma, sl) in enumerate(gom.items(), start=1):
            rows.append({
                "vat_tu_ca_mo_id": f"{ca['ca_phau_thuat_id']}-{i:02d}",
                "ca_phau_thuat_id": ca["ca_phau_thuat_id"], "ma_vat_tu": ma,
                "ten_vat_tu": VT_TEN[ma], "so_luong": sl, "dvt_ma": VT_DVT[ma],
            })
    return rows


def gen_snapshot_giuong(beds, dieu_tri, dang_dung):
    """50 giường × 3 ngày. `da_su_dung_flag` khớp ĐÚNG tập giường đang có người —
    BOR của M02 đếm theo cách này, lệch là ra số sai."""
    theo_giuong = {d["ma_giuong_benh"]: d for d in dieu_tri if d["trang_thai"] == TT_DANG_DT}
    rows, key = [], 0
    for off in range(2, -1, -1):
        d = ANCHOR - timedelta(days=off)
        for g in beds:
            key += 1
            dt = theo_giuong.get(g["ma"]) if g["ma"] in dang_dung else None
            rows.append({
                "snapshot_key": 5500000 + key, "ngay_key": dkey(d),
                "ma_giuong_benh_key": g["ma"], "ma_phong_ban": g["ward"],
                "da_su_dung_flag": b(bool(dt)),
                "ma_benh_nhan_key": dt["ma_benh_nhan"] if dt else "",
                "luot_dieu_tri_id": dt["luot_dieu_tri_id"] if dt else "",
                "so_gio_su_dung": 24.0 if dt else 0.0,
            })
    return rows


def gen_pacs(rng):
    """30 ngày × 4 khung giờ. Dung lượng TĂNG DẦN — ảnh chụp đã lưu thì không tự
    mất đi; đường dung lượng đi xuống là dấu hiệu dữ liệu bịa."""
    rows, da_dung = [], 11800.0
    for off in range(29, -1, -1):
        d = ANCHOR - timedelta(days=off)
        for gio, _ in KHUNG_GIO:
            da_dung += rng.uniform(1.5, 9.0)
            rows.append({"date_key": dkey(d), "time_key": gio * 100,
                         "dung_luong_da_dung_gb": round(da_dung, 2),
                         "tong_dung_luong_gb": 20000.0,
                         "ty_le_su_dung": round(da_dung / 20000 * 100, 2)})
    return rows


# ── M07: danh mục kho + tồn, NỐI VỚI TIÊU HAO THẬT CỦA M04 ───────────────────
def _xep_abc(items):
    """Gán `ma_nhom_ABC` theo ĐÚNG phương pháp ABC: xếp hạng theo GIÁ TRỊ tiêu thụ
    (đơn giá × sản lượng), cắt luỹ kế ≤70% → A · ≤90% → B · còn lại C.

    Gán tay từng mã thì con số trên màn hình chỉ là ý kiến; tính ra từ hai cột có
    sẵn thì kiểm lại được — và đó là điều kiện để phân biệt "phân loại sai" với
    "truy vấn sai". Mặt hàng MUA NGOÀI THẦU không có giá ⇒ không xếp được ⇒ để
    NULL; đó là trạng thái THẬT, không phải thiếu dữ liệu.
    """
    co_gia = [i for i in items if i["don_gia_thau"] is not None]
    co_gia.sort(key=lambda i: i["don_gia_thau"] * i["so_luong_thau"], reverse=True)
    tong = sum(i["don_gia_thau"] * i["so_luong_thau"] for i in co_gia)
    luy_ke = 0.0
    for i in co_gia:
        luy_ke += i["don_gia_thau"] * i["so_luong_thau"]
        r = luy_ke / tong if tong else 1.0
        i["ma_nhom_ABC"] = "A" if r <= 0.70 else ("B" if r <= 0.90 else "C")


def gen_kho(rng, ca_mo, vat_tu):
    """Danh mục 50 mã + tồn kho 3 ngày, TỒN GIẢM ĐÚNG BẰNG TIÊU HAO CỦA M04.

    Đây là mối nối M04 ↔ M07: `fact_vat_tu_phau_thuat` dùng chung bộ mã với
    `dim_thuoc_vtyt`, và chênh lệch tồn giữa hai ngày chốt liên tiếp của một mã
    VTYT bằng ĐÚNG số lượng đã tiêu hao trong các ca mổ ngày hôm đó. Bất biến này
    kiểm được bằng một câu SQL, nên "kho có liên thông với phòng mổ" là chuyện
    chứng minh được chứ không phải lời hứa.

    Trừ vào LÔ HẠN SỚM NHẤT trước (FEFO) — đúng thứ tự xuất kho thật.

    Độ phủ trạng thái được DỰNG CÓ CHỦ Ý (4 hết kho · 6 sắp hết · 40 đủ · 5 lô cận
    date · 2 lô đã quá hạn), vì nhìn màn hình trắng thì không biết là "kho đang ổn"
    hay "SQL hỏng".
    """
    out = {}
    out["dim_phan_nhom_abc"] = [{"ma_nhom_ABC": m, "mo_ta_nhom_ABC": t} for m, t in NHOM_ABC]
    out["dim_phan_nhom_ven"] = [{"ma_nhom_VEN": m, "mo_ta_nhom_VEN": t} for m, t in NHOM_VEN]
    out["dim_kho"] = [{"ma_kho": m, "ten_kho": t} for m, t in KHO]

    items = []
    for ma, ten, hc, hl, dd_, dvt, ven in THUOC:
        ma_dd, ten_dd = DUONG_DUNG[dd_]
        items.append({"ma_thuoc_vtyt": ma, "ten_thuoc_vtyt": ten, "ten_hoat_chat": hc,
                      "ma_duong_dung": ma_dd, "duong_dung": ten_dd, "ham_luong": hl,
                      "so_dang_ky": f"VN-{rng.randint(10000, 29999)}-{rng.randint(18, 25)}",
                      "don_vi_tinh": dvt, "phan_loai": "Thuốc nội trú", "ma_nhom_VEN": ven})
    for ma, ten, dvt, ven, _, _ in VTYT:
        items.append({"ma_thuoc_vtyt": ma, "ten_thuoc_vtyt": ten, "ten_hoat_chat": "",
                      "ma_duong_dung": "", "duong_dung": "", "ham_luong": "", "so_dang_ky": "",
                      "don_vi_tinh": dvt, "phan_loai": "VTYT hao phí", "ma_nhom_VEN": ven})
    for ma, ten, dvt, ven in HOA_CHAT:
        items.append({"ma_thuoc_vtyt": ma, "ten_thuoc_vtyt": ten, "ten_hoat_chat": "",
                      "ma_duong_dung": "", "duong_dung": "", "ham_luong": "", "so_dang_ky": "",
                      "don_vi_tinh": dvt, "phan_loai": "Hoá chất", "ma_nhom_VEN": ven})

    # 6/50 mã mua ngoài thầu — kéo theo không xếp được ABC, giữ nhánh "chưa phân
    # loại" luôn có dữ liệu để test.
    ngoai_thau = set(rng.sample([i["ma_thuoc_vtyt"] for i in items], 6))
    for i in items:
        ma = i["ma_thuoc_vtyt"]
        trong = ma not in ngoai_thau
        i["co_dau_thau"] = b(trong)
        i["ma_nhom_byt"] = f"Nhóm {rng.randint(1, 5)}" if i["phan_loai"] == "Thuốc nội trú" else ""
        if trong:
            bac = "cao" if ma in GIA_CAO else ("trung" if ma in GIA_TRUNG else "thap")
            gia_ds, luong_ds = BAC_GIA[bac]
            i["don_gia_thau"] = float(rng.choice(gia_ds))
            i["so_luong_thau"] = float(rng.choice(luong_ds))
            i["_dung_ngay"] = i["so_luong_thau"] / 365.0
        else:
            i["so_qd_thau"] = None
            i["don_gia_thau"] = i["so_luong_thau"] = None
            i["ma_nhom_ABC"] = None
            i["_dung_ngay"] = rng.uniform(0.5, 8.0)
        if trong:
            i["so_qd_thau"] = f"QĐ/SNQN/{rng.randint(100, 199)}"
        i["sl_ton_min"] = float(_tron(i["_dung_ngay"] * 14))
    _xep_abc(items)

    out["dim_thuoc_vtyt"] = [
        {"ma_thuoc_vtyt": i["ma_thuoc_vtyt"], "ten_thuoc_vtyt": i["ten_thuoc_vtyt"],
         "ten_hoat_chat": i["ten_hoat_chat"], "ma_duong_dung": i["ma_duong_dung"],
         "duong_dung": i["duong_dung"], "ham_luong": i["ham_luong"],
         "so_dang_ky": i["so_dang_ky"], "don_vi_tinh": i["don_vi_tinh"],
         "ma_nhom_byt": i["ma_nhom_byt"], "phan_loai": i["phan_loai"],
         "co_dau_thau": i["co_dau_thau"], "so_qd_thau": i["so_qd_thau"] or "",
         "so_luong_thau": "" if i["so_luong_thau"] is None else i["so_luong_thau"],
         "don_gia_thau": "" if i["don_gia_thau"] is None else i["don_gia_thau"],
         "sl_ton_min": i["sl_ton_min"],
         "ma_nhom_ABC": i.get("ma_nhom_ABC") or "", "ma_nhom_VEN": i["ma_nhom_VEN"]}
        for i in items]

    # ── Tiêu hao thật theo (mã, ngày) từ M04 ─────────────────────────────────
    ngay_ca = {c["ca_phau_thuat_id"]: c["time_bat_dau_phau_thuat"][:10] for c in ca_mo}
    tieu_hao = {}
    for v in vat_tu:
        d = ngay_ca.get(v["ca_phau_thuat_id"])
        if d:
            tieu_hao[(v["ma_vat_tu"], d)] = tieu_hao.get((v["ma_vat_tu"], d), 0) + v["so_luong"]

    # ── Trạng thái tồn: dựng có chủ ý ────────────────────────────────────────
    uu_tien = [i for i in items if i.get("ma_nhom_ABC") == "A" or i["ma_nhom_VEN"] == "V"]
    khac = [i for i in items if i not in uu_tien]
    rng.shuffle(uu_tien); rng.shuffle(khac)
    het = {i["ma_thuoc_vtyt"] for i in uu_tien[:2] + khac[:2]}          # 4 mã, ≥2 thuộc A/V
    sap = {i["ma_thuoc_vtyt"] for i in uu_tien[2:5] + khac[2:5]}        # 6 mã

    lo_rows = []
    for i in items:
        ma, mn = i["ma_thuoc_vtyt"], i["sl_ton_min"]
        vtyt = i["phan_loai"] != "Thuốc nội trú"
        khos = ["KHO03"] if vtyt else (["KHO01", "KHO02"] if rng.random() < 0.4 else ["KHO01"])
        n_lo = rng.randint(1, 2)
        tong = 0.0 if ma in het else (max(1.0, round(mn * rng.uniform(0.15, 0.8)))
                                      if ma in sap else round(mn * rng.uniform(1.5, 5.0)))
        phan = [round(tong / n_lo)] * n_lo
        phan[0] = tong - sum(phan[1:])
        for k, sl in enumerate(phan):
            lo_rows.append({"ma": ma, "kho": khos[k % len(khos)],
                            "so_lo": f"L{rng.randint(2400, 2612)}{k + 1:02d}",
                            "sl": float(max(0.0, sl)),
                            "han": ANCHOR + timedelta(days=rng.randint(120, 900)),
                            "fefo": k == 0})

    # 5 lô CÒN TỒN cận date (≤30 ngày) + 2 lô ĐÃ QUÁ HẠN nhưng vẫn còn tồn.
    # Quá hạn là trạng thái RIÊNG, không gộp vào cận date: một cái phải huỷ, một
    # cái phải xuất gấp — và card "sắp hết hạn 30 ngày" cố ý KHÔNG đếm lô quá hạn.
    con_ton = [r for r in lo_rows if r["sl"] > 0]
    for r in rng.sample(con_ton, 5):
        r["han"] = ANCHOR + timedelta(days=rng.randint(3, 28))
    for r in rng.sample([x for x in con_ton if x["han"] > ANCHOR + timedelta(days=60)], 2):
        r["han"] = ANCHOR - timedelta(days=rng.randint(5, 40))

    # ── Trải ngược 3 ngày: tồn ngày trước = tồn ngày sau + tiêu hao ngày sau ──
    snap, ton = [], {id(r): r["sl"] for r in lo_rows}
    for off in range(0, TON_KHO_DAYS):
        ngay = ANCHOR - timedelta(days=off)
        if off > 0:
            # Cộng ngược tiêu hao của NGÀY KẾ TIẾP (FEFO: trừ vào lô hạn sớm nhất).
            ke = (ANCHOR - timedelta(days=off - 1)).isoformat()
            for r in lo_rows:
                th = tieu_hao.get((r["ma"], ke), 0)
                if th and r["fefo"]:
                    ton[id(r)] += th
                elif not r["fefo"]:
                    ton[id(r)] += 0
            for r in lo_rows:
                if not tieu_hao.get((r["ma"], ke)):
                    # Mã không dùng trong ca mổ: tiêu hao thường ngày của kho.
                    ton[id(r)] += round(next(i["_dung_ngay"] for i in items
                                             if i["ma_thuoc_vtyt"] == r["ma"]) / 2, 1)
        for r in lo_rows:
            snap.append({"ngay_key": dkey(ngay), "ma_thuoc_vtyt": r["ma"], "ma_kho": r["kho"],
                         "so_lo": r["so_lo"], "han_su_dung": r["han"].isoformat(),
                         "sl_ton_kho": round(ton[id(r)], 1)})
    out["fact_ton_kho_snapshot"] = snap
    return out


# ── M10: chất lượng & an toàn người bệnh ─────────────────────────────────────
#
# Ba nghiệp vụ rời nhau nhưng CÙNG một bộ kỳ đánh giá, nên sinh trong một hàm:
# tách ra thì hai bên tự dựng danh mục kỳ và sớm muộn lệch nhau.
#
# Neo thời gian: kỳ MỚI NHẤT = kỳ chứa ANCHOR (quý 3/2026 và tháng 07/2026).
# Mọi truy vấn M10 neo theo "kỳ mới nhất CÓ DỮ LIỆU" chứ không theo `current_date`
# — xem chú thích ở khối SO_QUY_DANH_GIA về việc mã kỳ không được tịnh tiến.

def _quy(d: date) -> int:
    return (d.month - 1) // 3 + 1


def _lui_quy(nam: int, quy: int, n: int) -> tuple[int, int]:
    """Lùi `n` quý từ (nam, quy). Dùng số học tháng để không phải xử tay chuyện
    quý 1 lùi về quý 4 năm trước."""
    tong = nam * 4 + (quy - 1) - n
    return tong // 4, tong % 4 + 1


def _lui_thang(nam: int, thang: int, n: int) -> tuple[int, int]:
    tong = nam * 12 + (thang - 1) - n
    return tong // 12, tong % 12 + 1


def _cuoi_thang(nam: int, thang: int) -> date:
    return (date(nam, thang, 1) + timedelta(days=32)).replace(day=1) - timedelta(days=1)


def _ky_quy(n: int) -> list[dict]:
    """`n` quý gần nhất, CŨ TRƯỚC MỚI SAU. Kỳ cuối = quý chứa ANCHOR."""
    q0 = _quy(ANCHOR)
    out = []
    for i in range(n - 1, -1, -1):
        nam, quy = _lui_quy(ANCHOR.year, q0, i)
        bd = date(nam, (quy - 1) * 3 + 1, 1)
        out.append({"ma_ky": f"{nam}-Q{quy}", "ten_ky": f"Quý {quy}/{nam}",
                    "loai_ky": "QUY", "nam": nam, "so_ky": quy,
                    "ngay_bat_dau": bd.isoformat(),
                    "ngay_ket_thuc": _cuoi_thang(nam, (quy - 1) * 3 + 3).isoformat()})
    return out


def _ky_thang(n: int) -> list[dict]:
    """`n` tháng gần nhất, CŨ TRƯỚC MỚI SAU. Kỳ cuối = tháng chứa ANCHOR."""
    out = []
    for i in range(n - 1, -1, -1):
        nam, thang = _lui_thang(ANCHOR.year, ANCHOR.month, i)
        out.append({"ma_ky": f"{nam}-M{thang:02d}", "ten_ky": f"Tháng {thang}/{nam}",
                    "loai_ky": "THANG", "nam": nam, "so_ky": thang,
                    "ngay_bat_dau": date(nam, thang, 1).isoformat(),
                    "ngay_ket_thuc": _cuoi_thang(nam, thang).isoformat()})
    return out


# Phân bố điểm NỀN của 83 tiêu chí ở kỳ CŨ NHẤT (tổng 309 → TB 3,72). Không bốc
# đều 1–5: bộ tiêu chí thật có hình chuông lệch phải — phần lớn đạt mức 3–4, rất
# ít tiêu chí còn ở mức 1, và mức 5 là thiểu số. Bốc đều thì "Top 10 cần cải
# thiện" toàn mức 1 và biểu đồ mất hết ý nghĩa.
PHAN_BO_DIEM_NEN = [1] * 1 + [2] * 8 + [3] * 22 + [4] * 34 + [5] * 18
# Số tiêu chí được nâng 1 mức sau mỗi quý. 14/83 ≈ +0,17 điểm TB mỗi quý — đúng
# tầm "▲0.2 quý trước" mà spec lấy làm ví dụ, và là mức cải tiến còn tin được.
CAI_TIEN_MOI_QUY = 14
# Tiêu chí CHƯA CHẤM XONG ở kỳ đang chạy (co_du_lieu = 0, điểm NULL). Có mặt để
# nhánh "không tính vào mẫu số" luôn có dữ liệu chạy qua — không thì lỗi chia cho
# 83 thay vì chia cho số tiêu chí có dữ liệu sẽ không bao giờ lộ ra.
CHUA_CHAM_KY_CUOI = ["C7.5", "B3.3", "D3.3"]
# Nguồn số liệu: 60 tự động + 23 nhập tay (16 structured + 7 khảo sát) = 83, đúng
# tỷ lệ 72% mà spec nêu. Spec gộp 23 vào một nhóm "nhập structured" nhưng chính
# mẫu file import lại có cả KHAO_SAT — tách ra cho khớp cả hai chỗ.
SO_TU_DONG, SO_NHAP_STRUCTURED = 60, 16

# Tỷ lệ mục tiêu của từng chỉ tiêu KSNK: (tháng CŨ NHẤT → tháng MỚI NHẤT). Nội suy
# tuyến tính giữa hai mốc rồi thêm nhiễu. Cố ý cho vài chỉ tiêu VƯỢT NGƯỠNG ở các
# tháng đầu rồi về dưới ngưỡng — biểu đồ có đường ngưỡng mà mọi cột đều nằm dưới
# thì không phân biệt được "kiểm soát tốt" với "vẽ sai đường ngưỡng".
MUC_TIEU_KSNK = {
    "CLABSI": (2.1, 1.1),        # ngưỡng nội bộ 1.2 — vượt ở 3 tháng đầu
    "CAUTI": (2.6, 1.6),         # ngưỡng WHO 2.0 — vượt ở 2 tháng đầu
    "VAP": (6.2, 4.2),           # ngưỡng WHO 5.0 — vượt ở 3 tháng đầu
    "SSI": (2.4, 1.4),           # ngưỡng WHO 2.0 (%) — vượt ở 2 tháng đầu
    "HAI_CHUNG": (4.6, 3.1),     # ngưỡng WHO 5.0 — luôn đạt, cải thiện dần
    "VST": (78.0, 88.0),         # CHIỀU NGƯỢC: ngưỡng nội bộ 85, đạt từ tháng thứ 4
}
# Mẫu số nền của từng (chỉ tiêu, khoa). Số ngày-nguy cơ / số ca phẫu thuật / số cơ
# hội quan sát vệ sinh tay trong một tháng ở bệnh viện tuyến tỉnh ~50 giường.
MAU_SO_KSNK = {
    ("CLABSI", "PB001"): 1250, ("CLABSI", "PB005"): 860,
    ("CAUTI", "PB001"): 1580, ("CAUTI", "PB007"): 1120,
    ("VAP", "PB001"): 720,
    ("SSI", "PB002"): 412, ("SSI", "PB004"): 168,
    ("HAI_CHUNG", TOAN_VIEN): 4200,
    ("VST", TOAN_VIEN): 2100,
}
# Chỉ tiêu KHÔNG gửi `nguong_ap_dung` — bên nhận phải lùi về ngưỡng trong
# `dim_chi_tieu_ksnk`. Giữ một chỉ tiêu như vậy để nhánh fallback có dữ liệu chạy.
KSNK_KHONG_GUI_NGUONG = {"CAUTI"}


def _diem_ksnk(ty_le: float, nguong: float, chieu_tot: str) -> float:
    """Điểm tự đánh giá (thang 5) suy từ khoảng cách tới ngưỡng.

    Tính ra thay vì bốc ngẫu nhiên: có công thức thì kiểm lại được, và "điểm cao
    mà tỷ lệ vượt ngưỡng" trở thành mâu thuẫn thấy được chứ không phải chuyện
    thường. `r` < 1 nghĩa là ĐANG TỐT với cả hai chiều.
    """
    if not nguong:
        return 3.0
    r = ty_le / nguong if chieu_tot == "THAP_TOT" else (nguong / ty_le if ty_le else 9.9)
    if r <= 0.5:
        return 5.0
    if r <= 0.75:
        return 4.5
    if r <= 1.0:
        return 4.0
    if r <= 1.5:
        return 3.0
    return 2.0


def gen_chat_luong(rng) -> dict[str, list[dict]]:
    """9 bảng M10: 6 danh mục + 3 fact (83 tiêu chí · KSNK · sự cố y khoa).

    BA ĐIỀU ĐƯỢC DỰNG CÓ CHỦ Ý, vì nhìn màn hình trống thì không biết là "đúng là
    không có" hay "SQL hỏng":
      · Kỳ mới nhất có 3 tiêu chí CHƯA CHẤM (co_du_lieu = 0) — nhánh loại khỏi mẫu
        số trung bình luôn có dữ liệu chạy qua.
      · Mỗi mức NC0–NC3 và mỗi trạng thái RCA đều có ít nhất một sự cố TRONG THÁNG
        NEO — 4 card NC và cột trạng thái không bao giờ rỗng.
      · Vài chỉ tiêu KSNK vượt ngưỡng ở các tháng đầu rồi về dưới ngưỡng.

    `ban_ghi_hieu_luc` LUÔN = true, và đó không phải là bỏ sót độ phủ: khoá upsert
    của fact là (ma_ky, ma_tieu_chi, ma_phong_ban), nên bản ghi cũ và bản chấm lại
    có CÙNG khoá — bản sau đè bản trước, không thể cùng tồn tại để một bản mang cờ
    false. Cột vẫn được tôn trọng khi truy vấn (bên gửi có thể nạp lịch sử kèm cờ),
    nhưng bộ seed không dựng được trạng thái đó.
    """
    out = {}
    out["dim_loai_su_co"] = [
        {"id_loai_su_co": i, "ma_loai_su_co": ma, "loai_su_co_decs": mo_ta}
        for i, ma, mo_ta in LOAI_SU_CO]
    out["dim_trang_thai_rca"] = [
        {"ma_trang_thai": ma, "mo_ta_trang_thai_RCA": mo_ta, "la_da_dong": b(dong)}
        for ma, mo_ta, dong in TRANG_THAI_RCA]

    # ── Danh mục 83 tiêu chí ─────────────────────────────────────────────────
    tieu_chi = []
    for ma_chuong, ten_chuong, ds in CHUONG_TIEU_CHI:
        ma_phan = ma_chuong[0]
        for ma, ten in ds:
            tieu_chi.append({
                "id_tieu_chi": len(tieu_chi) + 1, "ma_tieu_chi": ma, "ten_tieu_chi": ten,
                "ma_phan": ma_phan, "ma_chuong": ma_chuong,
                "ten_chuong": f"CHƯƠNG {ma_chuong}. {ten_chuong}",
                "diem_toi_da": DIEM_TOI_DA,
                "phien_ban_bo_tieu_chi": BO_TIEU_CHI_VERSION,
                # Phần E = tiêu chí đặc thù chuyên khoa. Cờ này KHÔNG tự loại khỏi
                # mẫu số — việc đó do `co_du_lieu` của fact quyết định.
                "la_tieu_chi_dac_thu": b(ma_phan == "E")})
    if len(tieu_chi) != 83:
        raise SystemExit(f"Bộ tiêu chí phải đúng 83, đang có {len(tieu_chi)}")
    out["dim_tieu_chi_chat_luong"] = tieu_chi

    dem_phan = {p: sum(1 for t in tieu_chi if t["ma_phan"] == p) for p, _ in PHAN_TIEU_CHI}
    out["dim_phan_tieu_chi_cl"] = [
        {"id_phan_tieu_chi": i + 1, "ma_phan": ma,
         "ten_phan": f"{ten} ({dem_phan[ma]})", "so_tieu_chi": dem_phan[ma]}
        for i, (ma, ten) in enumerate(PHAN_TIEU_CHI)]

    # ── Kỳ đánh giá: quý (83 tiêu chí) + tháng (KSNK) trong MỘT danh mục ──────
    quy = _ky_quy(SO_QUY_DANH_GIA)
    thang = _ky_thang(SO_THANG_KSNK)
    out["dim_ky_danh_gia"] = [{"id_ky_danh_gia": i + 1, **k}
                              for i, k in enumerate(quy + thang)]

    out["dim_chi_tieu_ksnk"] = [
        {"id_chi_tieu_ksnk": i + 1, "ma_chi_tieu_ksnk": ma, "ten_chi_tieu_ksnk": ten,
         "nhom_chi_tieu": nhom, "ten_tu_so": tu, "ten_mau_so": mau,
         "he_so_quy_doi": he_so, "don_vi_tinh": dvt,
         "nguong_khuyen_cao_who": who,
         "nguong_noi_bo": "" if noi_bo is None else noi_bo, "chieu_tot": chieu}
        for i, (ma, ten, nhom, tu, mau, he_so, dvt, who, noi_bo, chieu)
        in enumerate(CHI_TIEU_KSNK)]

    # ── Fact 83 tiêu chí: điểm nền + cải tiến dần qua từng quý ───────────────
    ma_ds = [t["ma_tieu_chi"] for t in tieu_chi]
    nen = list(PHAN_BO_DIEM_NEN)
    rng.shuffle(nen)
    diem = dict(zip(ma_ds, nen))
    nguon = ["TU_DONG"] * SO_TU_DONG + ["NHAP_STRUCTURED"] * SO_NHAP_STRUCTURED
    nguon += ["KHAO_SAT"] * (len(ma_ds) - len(nguon))
    rng.shuffle(nguon)
    nguon_theo_ma = dict(zip(ma_ds, nguon))
    phan_theo_ma = {t["ma_tieu_chi"]: t["ma_phan"] for t in tieu_chi}

    danh_gia = []
    for qi, ky in enumerate(quy):
        if qi > 0:
            ung_vien = [m for m in ma_ds if diem[m] < DIEM_TOI_DA]
            for m in rng.sample(ung_vien, min(CAI_TIEN_MOI_QUY, len(ung_vien))):
                diem[m] += 1
        ky_cuoi = qi == len(quy) - 1
        for ma in ma_ds:
            chua_cham = ky_cuoi and ma in CHUA_CHAM_KY_CUOI
            d = diem[ma]
            ghi_chu = ""
            if chua_cham:
                ghi_chu = "Kỳ đang chạy — chưa hoàn thành thu thập minh chứng"
            elif d <= 2:
                ghi_chu = "Đã đưa vào kế hoạch cải tiến chất lượng của kỳ tới"
            danh_gia.append({
                "ma_ky": ky["ma_ky"], "ma_tieu_chi": ma, "ma_phan": phan_theo_ma[ma],
                "ma_phong_ban": TOAN_VIEN,
                "diem_danh_gia": "" if chua_cham else float(d),
                "co_du_lieu": b(not chua_cham),
                "ban_ghi_hieu_luc": b(True),
                "nguon_du_lieu": nguon_theo_ma[ma],
                "ghi_chu": ghi_chu})
    out["fact_danh_gia_tieu_chi_chat_luong"] = danh_gia

    # ── Fact giám sát nhiễm khuẩn ────────────────────────────────────────────
    nguong_dim = {c[0]: (c[8] if c[8] is not None else c[7]) for c in CHI_TIEU_KSNK}
    chieu_dim = {c[0]: c[9] for c in CHI_TIEU_KSNK}
    he_so_dim = {c[0]: c[5] for c in CHI_TIEU_KSNK}
    n_thang = len(thang)
    giam_sat = []
    for ti, ky in enumerate(thang):
        # 0 ở tháng cũ nhất → 1 ở tháng mới nhất.
        buoc = ti / (n_thang - 1) if n_thang > 1 else 1.0
        for ma_ct, *_ in CHI_TIEU_KSNK:
            dau, cuoi = MUC_TIEU_KSNK[ma_ct]
            muc_tieu = dau + (cuoi - dau) * buoc
            he_so, nguong, chieu = he_so_dim[ma_ct], nguong_dim[ma_ct], chieu_dim[ma_ct]
            for khoa in KHOA_GIAM_SAT[ma_ct]:
                mau = MAU_SO_KSNK[(ma_ct, khoa)]
                mau = int(mau * rng.uniform(0.88, 1.12))
                # Tử số suy từ tỷ lệ mục tiêu + nhiễu, rồi tỷ lệ được TÍNH LẠI từ
                # cặp tử/mẫu. Làm ngược lại (bốc tỷ lệ rồi bịa tử số) thì tỷ lệ và
                # tử/mẫu không khớp nhau — đúng thứ bất biến seed_check phải bắt.
                tu = round(muc_tieu * rng.uniform(0.82, 1.18) * mau / he_so)
                tu = max(0, int(tu))
                ty_le = round(tu / mau * he_so, 3) if mau else 0.0
                gui_nguong = ma_ct not in KSNK_KHONG_GUI_NGUONG
                ap_dung = nguong if gui_nguong else None
                dat = (ty_le <= nguong) if chieu == "THAP_TOT" else (ty_le >= nguong)
                ghi_chu = ""
                if not dat:
                    ghi_chu = ("Vượt ngưỡng — đã mở đợt giám sát tăng cường"
                               if chieu == "THAP_TOT"
                               else "Dưới ngưỡng — tăng cường tập huấn vệ sinh tay")
                giam_sat.append({
                    "ma_ky": ky["ma_ky"], "ma_chi_tieu_ksnk": ma_ct, "ma_phong_ban": khoa,
                    "so_ca_nhiem_khuan": tu, "so_ngay_nguy_co": mau, "ty_le": ty_le,
                    "nguong_ap_dung": "" if ap_dung is None else ap_dung,
                    "dat_nguong": b(dat),
                    "diem_danh_gia": _diem_ksnk(ty_le, nguong, chieu),
                    "ghi_chu": ghi_chu})
    out["fact_giam_sat_nhiem_khuan"] = giam_sat

    out["fact_su_co_y_khoa"] = _gen_su_co(rng)
    return out


# Phân bố mức độ trong THÁNG NEO — cố định, không bốc ngẫu nhiên: 4 card NC0–NC3
# phải cùng khác 0 thì mới phân biệt được "tháng này không có ca NC3" với "card
# hỏng". Tháng trước đó bốc theo tỷ trọng thực tế (near-miss chiếm đa số).
NC_THANG_NEO = ["NC0"] * 5 + ["NC1"] * 3 + ["NC2"] * 3 + ["NC3"] * 1
NC_THANG_TRUOC = ["NC0"] * 4 + ["NC1"] * 2 + ["NC2"] * 2
# Trạng thái RCA của các sự cố trong THÁNG NEO — cũng cố định, cùng lý do: cột
# "RCA Trạng thái" và quy tắc hiển thị DONE đều cần cả 4 trạng thái có mặt.
RCA_THANG_NEO = (["RCA_DTRA"] * 4 + ["RCA_PTICH"] * 3 + ["RCA_KPHUC"] * 3
                 + ["RCA_DONG"] * 2)


def _gen_su_co(rng) -> list[dict]:
    """Sự cố y khoa 3 tháng gần nhất, THÁNG NEO dày hơn hai tháng trước.

    Sự cố cũ (2 tháng trước) phần lớn ĐÃ ĐÓNG HỒ SƠ — đó là dáng thật của một hệ
    thống báo cáo đang chạy: hồ sơ mới thì đang điều tra, hồ sơ cũ thì đã kết luận.
    Nếu tất cả cùng "đang điều tra" thì cột trạng thái vô nghĩa, mà cũng chẳng ai
    tin một phòng QLCL để tồn 28 hồ sơ.

    HẠN XỬ LÝ (`time_deadline_xu_ly`) = mốc ghi nhận + số ngày theo mức độ. Cố ý
    để lại ÍT NHẤT MỘT hồ sơ QUÁ HẠN mà chưa đóng: đó là dòng mà màn hình phải làm
    nổi bật, và không có nó thì không kiểm được là quy tắc tô màu có chạy hay không.
    """
    theo_muc = {}
    for nc, khoa, mo_ta in KICH_BAN_SU_CO:
        theo_muc.setdefault(nc, []).append((khoa, mo_ta))
    dem_kich_ban = {nc: 0 for nc in theo_muc}

    def _kich_ban(nc: str) -> tuple[str, str]:
        """Lấy kịch bản kế tiếp của mức `nc`, xoay vòng — mỗi mô tả dùng lại thì
        cách nhau xa, không hai dòng liền nhau giống hệt."""
        ds = theo_muc[nc]
        kb = ds[dem_kich_ban[nc] % len(ds)]
        dem_kich_ban[nc] += 1
        return kb

    ds_sinh = []                      # (ngày, mức NC) theo thứ tự thời gian
    for lui in (2, 1, 0):
        nam, th = _lui_thang(ANCHOR.year, ANCHOR.month, lui)
        dau = date(nam, th, 1)
        # Tháng neo chỉ chạy tới ANCHOR — sự cố "ghi nhận" sau ngày neo là ghi nhận
        # ở tương lai, và sau khi loader tịnh tiến thời gian thì nó thành ngày mai.
        cuoi = ANCHOR if lui == 0 else _cuoi_thang(nam, th)
        nc_ds = list(NC_THANG_NEO if lui == 0 else NC_THANG_TRUOC)
        rng.shuffle(nc_ds)
        so_ngay = (cuoi - dau).days
        ngay_ds = sorted(dau + timedelta(days=rng.randint(0, so_ngay))
                         for _ in range(len(nc_ds)))
        ds_sinh += list(zip(ngay_ds, nc_ds))

    rows = []
    rca_neo = list(RCA_THANG_NEO)
    rng.shuffle(rca_neo)
    thang_neo = (ANCHOR.year, ANCHOR.month)
    for i, (ngay, nc) in enumerate(ds_sinh):
        khoa, mo_ta = _kich_ban(nc)
        ghi_nhan = at(ngay, rng.randint(7, 21), rng.choice([0, 10, 15, 20, 30, 40, 45, 50]))
        han = at(ngay + timedelta(days=DEADLINE_NGAY[nc]), 17, 0)
        if (ngay.year, ngay.month) == thang_neo:
            trang_thai = rca_neo.pop() if rca_neo else "RCA_DTRA"
            # Hồ sơ mới ghi nhận trong tuần thì chưa thể "đã đóng" — sửa lại cho
            # khỏi mâu thuẫn với chính mốc thời gian của nó.
            if (ANCHOR - ngay).days <= 5 and trang_thai != "RCA_DTRA":
                trang_thai = "RCA_DTRA"
        else:
            trang_thai = RCA_DONG if rng.random() < 0.8 else "RCA_KPHUC"
        rows.append({
            "id_su_co": f"SC-{ANCHOR.year % 100:02d}-{i + 1:04d}",
            "phan_loai_su_co": (PHAN_LOAI_NEAR_MISS if nc == NEAR_MISS_MA
                                else PHAN_LOAI_SU_CO),
            "ma_loai_su_co": nc,
            "ma_trang_thai_RCA": trang_thai,
            "ma_phong_ban": khoa,
            "mo_ta_su_co": mo_ta,
            "time_ghi_nhan_su_co": iso(ghi_nhan),
            "time_deadline_xu_ly": iso(han)})

    # Bảo đảm có ÍT NHẤT MỘT hồ sơ quá hạn mà chưa đóng, trong tháng neo. Không ép
    # thì bộ dữ liệu có thể tình cờ sạch bong và quy tắc tô màu quá hạn không bao
    # giờ chạy — thứ chỉ lộ ra ở môi trường thật, vào đúng lúc không nên lộ.
    qua_han = [r for r in rows
               if r["ma_trang_thai_RCA"] != RCA_DONG
               and datetime.fromisoformat(r["time_deadline_xu_ly"]) < ANCHOR_NOW]
    if not qua_han:
        ung_vien = [r for r in rows
                    if r["ma_trang_thai_RCA"] != RCA_DONG
                    and datetime.fromisoformat(r["time_ghi_nhan_su_co"]).date().month
                    == ANCHOR.month]
        r = ung_vien[0]
        r["time_deadline_xu_ly"] = iso(at(ANCHOR - timedelta(days=3), 17, 0))
    return rows


# ── M06: tài chính — chỉ định · thu ngân · hồ sơ BHYT · kế hoạch ─────────────
#
# CHẠY SAU CÙNG và đọc gần như mọi fact đã sinh: mỗi dòng thu tiền phải truy ngược
# được về một lượt khám / xét nghiệm / ca mổ / ngày giường CÓ THẬT. Xem khối
# "DANH MỤC TÀI CHÍNH" ở đầu file về lý do.

def _thang_key(d: date) -> int:
    """YYYYMM — khoá tháng của `fact_ke_hoach_doanh_thu`. KHÔNG phải ngay_key."""
    return d.year * 100 + d.month


def _so_ngay_thang(nam: int, thang: int) -> int:
    return _cuoi_thang(nam, thang).day


def _tach_tien(tong: int, doi_tuong: int) -> tuple[int, int, int, int, int]:
    """Chia một khoản thu thành (bhyt_tra, bh_tu_tra, bn_tra, bncct, bntt).

    `bntt` tính bằng PHÉP TRỪ chứ không nhân tỷ lệ cuối: mấy lần làm tròn độc lập
    thì tổng các cột lệch tổng chung vài đồng, và bất biến
    `thanh_tien = bhyt_tra + bh_tu_tra + bncct + bntt` vỡ ở đúng những dòng không
    ai để ý.

    `bn_tra` = `bncct + bntt` — TIỀN TÚI BỆNH NHÂN, không gồm phần bảo hiểm nào.
    """
    r_bh, r_bh_tu, r_cct = CO_CAU_CHI_TRA[doi_tuong]
    bhyt = round(tong * r_bh)
    bh_tu = round(tong * r_bh_tu)
    bncct = round(tong * r_cct)
    bntt = tong - bhyt - bh_tu - bncct
    return bhyt, bh_tu, bncct + bntt, bncct, bntt


def gen_tai_chinh(rng, tables, pop, beds, ca_mo) -> dict[str, list[dict]]:
    """9 bảng M06: 5 danh mục + 4 fact (chỉ định · thu ngân · hồ sơ BHYT · kế hoạch).

    BỐN THỨ ĐƯỢC DỰNG CÓ CHỦ Ý, vì màn hình trống thì không phân biệt được "đúng
    là không có" với "SQL hỏng":
      · Đủ 4 loại phiếu (Thu tiền · Tạm ứng · Hoàn ứng · Miễn giảm) và chỉ loại
        đầu mang `la_doanh_thu` — nhánh "loại tạm ứng khỏi doanh thu" luôn có dữ
        liệu chạy qua.
      · Đủ 4 trạng thái hồ sơ BHYT, và có hồ sơ ĐÃ CÓ KẾT QUẢ để denial rate với
        days-in-A/R có mẫu số.
      · Có hồ sơ đối soát ĐÚNG NGÀY NEO với lỗi RPA — card "Sai lệch RPA phát hiện"
        lọc theo ngày đối soát hiện tại.
      · Cả ba cột tiền của bệnh nhân (`bhyt_tra` · `bncct` · `bntt`) đều khác 0 ở
        một số dòng.

    ĐỢT NỘI TRÚ CÒN NẰM CHỈ CÓ TẠM ỨNG, KHÔNG CÓ DOANH THU — đúng nghiệp vụ: viện
    phí nội trú ghi nhận tại thời điểm quyết toán ra viện. Vì thế doanh thu của bộ
    seed nghiêng hẳn về ngoại trú, và đó không phải lỗi.
    """
    out = {}
    out["dim_doi_tuong_thanh_toan"] = [
        {"doi_tuong_key": k, "ten_doi_tuong": ten, "nhom": nhom}
        for k, ten, nhom in DOI_TUONG_TT]
    out["dim_trang_thai_hs_bhyt"] = [
        {"ma_trang_thai_BHYT": ma, "mo_ta_trang_thai": mo_ta, "la_ket_qua_cuoi": b(cuoi)}
        for ma, mo_ta, cuoi in TRANG_THAI_HS_BHYT]
    out["dim_ma_benh_icd10"] = [
        {"ma_benh_ICD10": ma, "ma_benh_ICD10_ten": ten}
        for ma, ten, _khoa in MA_BENH_ICD10]

    # ── Danh mục dịch vụ thu tiền: dựng TỪ các danh mục đã có ────────────────
    # Không gõ lại một danh mục riêng: mã dịch vụ phải khớp đúng thứ M01/M03/M04
    # sinh ra, nếu không thì "chỉ định" và "thu tiền" nói về hai bộ dịch vụ khác
    # nhau và không đối chiếu được dòng nào.
    ten_thuoc = {m: t for m, t, *_ in THUOC}
    dv_rows = [{"ma_dich_vu": ma, "ten_dich_vu": ten, "loai_dich_vu": "Khám",
                "don_gia_chuan": gia} for ma, ten, gia in GIA_KHAM]
    dv_rows += [{"ma_dich_vu": f"DV_{ma}", "ten_dich_vu": ten, "loai_dich_vu": "CLS",
                 "don_gia_chuan": GIA_XN[ma]} for ma, ten, *_ in XET_NGHIEM]
    dv_rows += [{"ma_dich_vu": f"DV_{ma}", "ten_dich_vu": ten, "loai_dich_vu": "CLS",
                 "don_gia_chuan": GIA_CDHA[ma]} for ma, ten, *_ in DICH_VU_CDHA]
    dv_rows += [{"ma_dich_vu": ma, "ten_dich_vu": ten, "loai_dich_vu": "PTTT",
                 "don_gia_chuan": GIA_PHAU_THUAT[ma]} for ma, ten, _ in DICH_VU_PT]
    dv_rows += [{"ma_dich_vu": ma, "ten_dich_vu": f"Ngày giường {loai.lower()}",
                 "loai_dich_vu": "Giường", "don_gia_chuan": gia}
                for loai, (ma, gia) in GIA_GIUONG.items()]
    dv_rows += [{"ma_dich_vu": ma, "ten_dich_vu": ten_thuoc[ma], "loai_dich_vu": "Thuốc",
                 "don_gia_chuan": gia} for ma, gia in GIA_THUOC.items()]
    dv_rows += [{"ma_dich_vu": ma, "ten_dich_vu": VT_TEN[ma], "loai_dich_vu": "VT",
                 "don_gia_chuan": gia} for ma, gia in GIA_VAT_TU.items()]
    out["dim_dich_vu_vien_phi"] = dv_rows
    don_gia = {r["ma_dich_vu"]: r["don_gia_chuan"] for r in dv_rows}

    # ── Đối tượng thanh toán của từng bệnh nhân ──────────────────────────────
    # Gắn CỐ ĐỊNH theo bệnh nhân, không bốc lại mỗi dòng thu: một người mà lúc BHYT
    # lúc viện phí trong cùng một đợt là dữ liệu tự mâu thuẫn, và biểu đồ cơ cấu
    # doanh thu sẽ không bao giờ khớp với số thẻ BHYT trong `dim_benh_nhan`.
    ds_dt = list(PHAN_BO_DOI_TUONG)
    rng.shuffle(ds_dt)
    doi_tuong = {p["bn"]["ma_benh_nhan"]: dt for p, dt in zip(pop, ds_dt)}

    dieu_tri = tables["fact_dieu_tri"]
    luot_cua_bn = {r["ma_benh_nhan"]: int(r["luot_dieu_tri_id"]) for r in dieu_tri}
    loai_giuong = {g["ma"]: g["loai"] for g in beds}
    ke_toan = [n["ma_nhan_vien"] for n in tables["dim_nhan_vien"]
               if n["vai_tro"] == "Kế toán viện phí"]
    giam_dinh = [n["ma_nhan_vien"] for n in tables["dim_nhan_vien"]
                 if n["vai_tro"] == "Giám định BHYT"]
    ten_doi_tuong = {k: ten for k, ten, _ in DOI_TUONG_TT}

    # ── dim_dot_dieu_tri (SCD2) ──────────────────────────────────────────────
    # Mỗi đợt ít nhất 1 phiên bản. Cứ 5 đợt có 1 đợt ĐỔI ĐỐI TƯỢNG giữa chừng (thẻ
    # BHYT hết hạn / chuyển sang giường dịch vụ) để nhánh SCD2 có dữ liệu thật:
    # bảng chỉ toàn `is_current = 1` thì không kiểm được là truy vấn có lọc phiên
    # bản hiệu lực hay chỉ tình cờ đúng.
    dot = []
    for i, r in enumerate(dieu_tri):
        luot, bn = int(r["luot_dieu_tri_id"]), r["ma_benh_nhan"]
        vao = datetime.fromisoformat(r["time_nhap_vien_dt"])
        dt_dau = doi_tuong[bn]
        doi_giua_chung = i % 5 == 2
        moc_doi = vao + timedelta(days=2) if doi_giua_chung else None
        dot.append({
            "luot_dieu_tri_id": luot, "benh_nhan_key": bn,
            "ngay_vao": vao.date().isoformat(),
            "doi_tuong_key": dt_dau, "doi_tuong_hien_hanh": ten_doi_tuong[dt_dau],
            "hieu_luc_tu": iso(vao),
            "hieu_luc_den": iso(moc_doi), "is_current": b(not doi_giua_chung)})
        if doi_giua_chung:
            dt_sau = DT_VIEN_PHI if dt_dau == DT_BHYT else DT_BHYT
            dot.append({
                "luot_dieu_tri_id": luot, "benh_nhan_key": bn,
                "ngay_vao": vao.date().isoformat(),
                "doi_tuong_key": dt_sau, "doi_tuong_hien_hanh": ten_doi_tuong[dt_sau],
                "hieu_luc_tu": iso(moc_doi), "hieu_luc_den": "", "is_current": b(True)})
    out["dim_dot_dieu_tri"] = dot

    # ── fact_chi_dinh_dich_vu ────────────────────────────────────────────────
    chi_dinh = []

    def _cd(moc: datetime, bn: str, ma_dv: str, khoa: str, nv: str | None,
            luot: int | None, sl: float, da_thu: bool):
        # ĐƠN GIÁ ÁP DỤNG = giá danh mục × hệ số của ĐỐI TƯỢNG THANH TOÁN.
        #
        # `dim_dich_vu_vien_phi.don_gia_chuan` giữ nguyên là GIÁ CHUẨN của danh mục;
        # `fact_chi_dinh_dich_vu.don_gia` là giá THỰC ÁP cho lần chỉ định này. Hai
        # tên cột khác nhau ngay từ đầu chính là vì chúng được phép khác nhau — đây
        # là lần đầu tiên điều đó thành thật. Xem `HE_SO_GIA`.
        dt_bn = doi_tuong[bn]
        gia = round(don_gia[ma_dv] * HE_SO_GIA[dt_bn])
        chi_dinh.append({
            "id_chi_dinh": f"CD{moc.strftime('%Y%m%d')}-{len(chi_dinh) + 1:05d}",
            "date_key": dkey(moc.date()),
            # dim_time chốt theo GIỜ (24 dòng HH00) — phút phải quy về 0, không thì
            # join sang dim_time hụt và biểu đồ theo giờ mất cột.
            "time_key": moc.hour * 100,
            "ma_benh_nhan": bn, "ma_dich_vu": ma_dv, "ma_phong_ban": khoa,
            "ma_nhan_vien": nv or "",
            "doi_tuong_key": dt_bn,
            "luot_dieu_tri_id": "" if luot is None else luot,
            "so_luong": float(sl), "don_gia": float(gia),
            "thanh_tien": float(round(gia * sl)),
            "trang_thai": "Đã thu" if da_thu else "Chưa thu"})

    for r in tables["fact_kham_chua_benh"]:
        moc = datetime.fromisoformat(r["time_dang_ky_kham"])
        ma_dv = "DV_KHAM02" if r["is_ca_cap_cuu"] == "true" else "DV_KHAM01"
        _cd(moc, r["benh_nhan_ma"], ma_dv, r["ma_phong_ban"], r["ma_nhan_vien"] or None,
            None, 1, bool(r["time_thanh_toan"]))

    for r in tables["fact_ket_qua_xn"]:
        if not r["t_chi_dinh"]:
            continue
        _cd(datetime.fromisoformat(r["t_chi_dinh"]), r["ma_benh_nhan"],
            f"DV_{r['ma_xn']}", r["ma_khoa_cd"], r["ma_bs_dieu_tri"], None, 1,
            bool(r["t_tra_kq"]))

    for r in tables["fact_cdha"]:
        if not r["t_chi_dinh"]:
            continue
        _cd(datetime.fromisoformat(r["t_chi_dinh"]), r["ma_benh_nhan"],
            f"DV_{r['ma_dv_cdha']}", r["ma_khoa_cd"], r["ma_bs_doc"], None, 1,
            bool(r["t_tra_kq"]))

    # Ca mổ + vật tư dùng trong ca. Ca LỊCH SỬ (mã PTH…) không thuộc đợt nội trú
    # nào nên tính là mổ trong ngày (luot = NULL) — cũng chính là thứ làm doanh thu
    # các ngày trước có phần "PTTT", không chỉ trơ mỗi tiền khám.
    vt_theo_ca = {}
    for v in tables["fact_vat_tu_phau_thuat"]:
        vt_theo_ca.setdefault(v["ca_phau_thuat_id"], []).append(v)
    bn_co_mo = {c["benh_nhan_ma"] for c in ca_mo
                if not c["ca_phau_thuat_id"].startswith("PTH")}
    for ca in ca_mo:
        moc = datetime.fromisoformat(ca["time_bat_dau_phau_thuat"])
        bn, khoa = ca["benh_nhan_ma"], ca["ma_phong_ban"]
        luot = luot_cua_bn.get(bn) if not ca["ca_phau_thuat_id"].startswith("PTH") else None
        xong = bool(ca["time_ket_thuc_phau_thuat"])
        _cd(moc, bn, ca["ma_dich_vu"], khoa, ca["bac_si_pt"], luot, 1, xong)
        for v in vt_theo_ca.get(ca["ca_phau_thuat_id"], [])[:2]:
            if v["ma_vat_tu"] in GIA_VAT_TU:
                _cd(moc, bn, v["ma_vat_tu"], khoa, ca["bac_si_pt"], luot,
                    int(v["so_luong"]), xong)

    # Ngày giường + thuốc nội trú — phần chi phí của đợt nằm viện.
    for r in dieu_tri:
        luot, bn = int(r["luot_dieu_tri_id"]), r["ma_benh_nhan"]
        vao = datetime.fromisoformat(r["time_nhap_vien_dt"])
        ra = datetime.fromisoformat(r["time_ra_vien"]) if r["time_ra_vien"] else None
        ma_gb, _gia = GIA_GIUONG[loai_giuong[r["ma_giuong_benh"]]]
        # Ngày giường tính tới hôm nay với ca CÒN NẰM, tới ngày ra viện với ca đã
        # ra — đúng cách bệnh viện tính, và nhờ vậy chi phí của ca còn nằm vẫn tăng
        # dần thay vì đứng im ở 0.
        #
        # KẸP TRẦN Ở NGÀY NEO: `fact_dieu_tri` của M02 có vài ca `time_ra_vien` rơi
        # SAU ngày neo (kịch bản RA_VIEN bốc 2–8 ngày nằm từ một ngày vào bất kỳ
        # trong 12 ngày trước). Không kẹp thì bộ seed ghi nhận chi phí và doanh thu
        # ở TƯƠNG LAI — card "doanh thu hôm nay" vẫn đúng, nhưng "doanh thu tháng"
        # cộng cả tiền của ngày mai và không ai hiểu vì sao lệch.
        het = min((ra or at(ANCHOR, 23, 59)).date(), ANCHOR)
        ngay = vao.date()
        da_thu = ra is not None and ra.date() <= ANCHOR
        while ngay <= het:
            _cd(at(ngay, 8, 0), bn, ma_gb, r["ma_phong_ban"], r["ma_bac_si_dt"],
                luot, 1, da_thu)
            ngay += timedelta(days=1)
        # Thuốc nội trú bốc trong danh mục ĐIỀU TRỊ; Propofol và Morphin là thuốc
        # mê/giảm đau sau mổ nên chỉ cấp cho đợt CÓ CA MỔ. Bốc chung cả 8 mã thì
        # bệnh nhân nằm theo dõi tăng huyết áp cũng được kê Propofol.
        for ma_t in rng.sample(THUOC_NOI_TRU, 3):
            _cd(vao + timedelta(days=1, hours=1), bn, ma_t, r["ma_phong_ban"],
                r["ma_bac_si_dt"], luot, rng.choice([1, 2, 4, 10]), da_thu)
        if bn in bn_co_mo:
            _cd(vao + timedelta(days=1, hours=2), bn, rng.choice(THUOC_HAU_PHAU),
                r["ma_phong_ban"], r["ma_bac_si_dt"], luot, rng.choice([1, 2]), da_thu)

    chi_dinh.sort(key=lambda r: (r["date_key"], r["time_key"], r["id_chi_dinh"]))
    out["fact_chi_dinh_dich_vu"] = chi_dinh

    # ── fact_thu_ngan ────────────────────────────────────────────────────────
    thu = []
    so_phieu_cua = {}

    def _so_phieu(bn: str, d: date) -> str:
        """Một bệnh nhân · một ngày · một số phiếu. Nhiều dòng dịch vụ dùng chung
        số phiếu đó — đúng hình dạng phiếu thu thật, và là thứ làm cột `so_phieu`
        có nghĩa (nếu mỗi dòng một số phiếu thì cột đó chỉ là khoá thứ hai)."""
        key = (bn, d)
        if key not in so_phieu_cua:
            so_phieu_cua[key] = f"PT-{d.year}-{len(so_phieu_cua) + 1:05d}"
        return so_phieu_cua[key]

    def _thu(moc: datetime, bn: str, ma_dv: str | None, khoa: str, luot: int | None,
             tong: int, loai: str, vao=None, ra=None):
        dt = doi_tuong[bn]
        # TẠM ỨNG / HOÀN ỨNG / MIỄN GIẢM không đi qua cơ cấu chi trả của BHYT: đó
        # là tiền của bệnh nhân đưa vào hoặc lấy ra, không phải tiền dịch vụ.
        if loai == "Thu tiền":
            bhyt, bh_tu, bn_tra, bncct, bntt = _tach_tien(tong, dt)
        else:
            bhyt, bh_tu, bn_tra, bncct, bntt = 0, 0, tong, 0, tong
        thu.append({
            "id_thu_ngan": f"TN{moc.strftime('%Y%m%d')}-{len(thu) + 1:05d}",
            "date_key": dkey(moc.date()), "time_key": moc.hour * 100,
            "ma_benh_nhan": bn, "ma_dich_vu": ma_dv or "", "ma_phong_ban": khoa,
            "ma_nhan_vien": ke_toan[len(thu) % len(ke_toan)],
            "doi_tuong_key": dt, "luot_dieu_tri_id": "" if luot is None else luot,
            "time_vao_vien": iso(vao), "time_ra_vien": iso(ra),
            "so_phieu": _so_phieu(bn, moc.date()), "loai_phieu": loai,
            "thanh_tien": float(tong), "bhyt_tra": float(bhyt),
            "bh_tu_tra": float(bh_tu), "bn_tra": float(bn_tra),
            "bncct": float(bncct), "bntt": float(bntt),
            # Quy tắc spec rút gọn còn một vế vì trong bộ dữ liệu này hai vế trùng
            # nhau: phiếu quyết toán nội trú cũng mang loai_phieu = 'Thu tiền'.
            "la_doanh_thu": b(loai == "Thu tiền")})

    cd_theo_luot = {}
    for c in chi_dinh:
        if c["luot_dieu_tri_id"] == "":
            # NGOẠI TRÚ: thu ngay tại quầy sau khi dịch vụ hoàn thành.
            if c["trang_thai"] != "Đã thu":
                continue
            ngay_cd = datetime.strptime(str(c["date_key"]), "%Y%m%d").date()
            moc = at(ngay_cd, c["time_key"] // 100, 0)
            _thu(moc + timedelta(minutes=45), c["ma_benh_nhan"], c["ma_dich_vu"],
                 c["ma_phong_ban"], None, int(c["thanh_tien"]), "Thu tiền")
        else:
            cd_theo_luot.setdefault(int(c["luot_dieu_tri_id"]), []).append(c)

    da_mien_giam = False
    da_quyet_toan = 0        # số đợt ĐÃ quyết toán — nhịp phiếu Hoàn ứng đếm trên nó
    for i, r in enumerate(dieu_tri):
        luot, bn = int(r["luot_dieu_tri_id"]), r["ma_benh_nhan"]
        vao = datetime.fromisoformat(r["time_nhap_vien_dt"])
        ra = datetime.fromisoformat(r["time_ra_vien"]) if r["time_ra_vien"] else None
        _thu(vao + timedelta(minutes=30), bn, None, r["ma_phong_ban"], luot,
             TAM_UNG_MUC[i % len(TAM_UNG_MUC)], "Tạm ứng", vao, ra)
        # CÒN NẰM (hoặc ra viện sau ngày neo — xem chú thích kẹp trần ở phần ngày
        # giường) ⇒ chưa quyết toán ⇒ CHƯA GHI NHẬN DOANH THU. Đúng nghiệp vụ: viện
        # phí nội trú vào sổ tại thời điểm quyết toán ra viện.
        if ra is None or ra.date() > ANCHOR:
            continue
        for c in cd_theo_luot.get(luot, []):
            _thu(ra, bn, c["ma_dich_vu"], c["ma_phong_ban"], luot,
                 int(c["thanh_tien"]), "Thu tiền", vao, ra)
        # Hoàn ứng phần tạm ứng thừa và một phiếu miễn giảm — hai loại phiếu còn lại
        # của danh mục, để nhánh "không tính vào doanh thu" được kiểm bằng cả ba loại
        # chứ không riêng tạm ứng.
        #
        # ĐẾM TRÊN ĐỢT ĐÃ QUYẾT TOÁN, KHÔNG THEO CHỈ SỐ `i` CỦA CẢ BẢNG. `i` chạy qua
        # cả đợt còn nằm (đã `continue` ở trên), nên chỉ cần một đợt đổi nhánh là
        # parity trượt và bộ seed KHÔNG còn phiếu Hoàn ứng nào — `phu()` của
        # `seed_check` báo thiếu 'Hoàn ứng' mà không ai đoán được vì sao. Đã xảy ra
        # đúng như vậy khi chặn mốc ra viện ở tương lai: hai đợt RA_VIEN có ngày ra
        # vượt mốc neo bị chuyển thành "còn nằm", và phiếu Hoàn ứng duy nhất biến mất.
        #
        # Đây đúng cái bẫy mà phiếu Miễn giảm ngay dưới đã gỡ bằng cờ `da_mien_giam`,
        # và nhịp từ chối hồ sơ BHYT đã gỡ bằng `da_co_ket_qua`. Ba chỗ, một bài học.
        da_quyet_toan += 1
        if da_quyet_toan % 2 == 1:
            _thu(ra + timedelta(minutes=20), bn, None, r["ma_phong_ban"], luot,
                 round(TAM_UNG_MUC[i % len(TAM_UNG_MUC)] * 0.3), "Hoàn ứng", vao, ra)
        if not da_mien_giam:
            # Gắn vào ĐỢT QUYẾT TOÁN ĐẦU TIÊN, không phải `i == 0`: đợt số 0 có thể
            # là ca còn nằm và khi đó phiếu miễn giảm biến mất khỏi bộ seed mà không
            # có gì báo — đã xảy ra đúng như vậy ở bản đầu.
            _thu(ra + timedelta(minutes=25), bn, None, r["ma_phong_ban"], luot,
                 500000, "Miễn giảm", vao, ra)
            da_mien_giam = True

    thu.sort(key=lambda r: (r["date_key"], r["time_key"], r["id_thu_ngan"]))
    out["fact_thu_ngan"] = thu

    # ── fact_ke_hoach_doanh_thu ──────────────────────────────────────────────
    # SUY NGƯỢC TỪ DOANH THU THẬT CỦA THÁNG NEO (xem `KH_HE_SO_DAT`), rồi áp cùng
    # một đường kế hoạch đó cho các tháng còn lại với hệ số của `KH_HE_SO_THANG_KHAC`.
    #
    # HAI ĐIỀU PHẢI GIẢI THÍCH, vì cả hai đều dễ bị "sửa lại cho đúng" rồi hỏng:
    #
    # 1. QUY ĐỔI ĐỦ THÁNG. Tháng neo mới chạy tới ngày 27, nên kế hoạch phải dựng
    #    trên doanh thu ĐÃ QUY ĐỔI đủ 31 ngày. Không quy đổi thì kế hoạch thấp hơn
    #    thực tế cả tháng và card báo "đạt 118% kế hoạch" ngay giữa tháng.
    #
    # 2. THÁNG TRƯỚC KHÔNG DÙNG DOANH THU CỦA CHÍNH NÓ. Lịch sử của bộ seed mỏng dần
    #    về quá khứ (89 ngày lượt khám nhưng chỉ ~4 lượt/ngày, còn ngày neo có trọn
    #    50 hành trình), nên kế hoạch suy từ doanh thu tháng 4 sẽ ra một con số bé
    #    tí và tháng đó "đạt 400% kế hoạch". Kế hoạch là thứ Phòng TCKT giao TỪ ĐẦU
    #    NĂM theo năng lực bệnh viện, không phải suy ngược từ số đã đạt của từng
    #    tháng — dựng một đường kế hoạch phẳng theo năng lực mới là cách mô phỏng
    #    đúng. Hệ quả: chỉ %KH của THÁNG NEO là con số nói được điều gì; các tháng
    #    trước cố tình để thấp và điều đó được ghi trong tài liệu khai báo dữ liệu.
    dt_thang_khoa = {}
    for r in thu:
        if r["la_doanh_thu"] != "true":
            continue
        k = str(r["date_key"])
        khoa_thang = (int(k[:4]) * 100 + int(k[4:6]), r["ma_phong_ban"])
        dt_thang_khoa[khoa_thang] = dt_thang_khoa.get(khoa_thang, 0.0) + r["thanh_tien"]

    thang_neo = _thang_key(ANCHOR)
    quy_doi_du_thang = _so_ngay_thang(ANCHOR.year, ANCHOR.month) / ANCHOR.day
    ke_hoach = []
    for j in range(-KH_THANG_TRUOC, KH_THANG_SAU + 1):
        nam, thang = _lui_thang(ANCHOR.year, ANCHOR.month, -j)
        he_so = KH_HE_SO_THANG_KHAC[j + KH_THANG_TRUOC]
        for khoa, _ten, _loai in DEPTS:
            nen = dt_thang_khoa.get((thang_neo, khoa), 0.0) * quy_doi_du_thang
            # Khoa không phát sinh doanh thu nào trong tháng neo vẫn phải có kế
            # hoạch: card "% kế hoạch" mà mẫu số NULL thì hiện "—", và người đọc
            # không phân biệt được "chưa nhập kế hoạch" với "chưa có doanh thu".
            kh = round(nen / KH_HE_SO_DAT * he_so, -6) or 1000000.0
            ke_hoach.append({"thang_key": nam * 100 + thang, "ma_phong_ban": khoa,
                             "ke_hoach_doanh_thu": float(kh)})
    out["fact_ke_hoach_doanh_thu"] = ke_hoach

    # ── fact_ra_soat_ho_so_bhyt ──────────────────────────────────────────────
    out["fact_ra_soat_ho_so_bhyt"] = _gen_ho_so_bhyt(
        rng, doi_tuong, dieu_tri, chi_dinh, giam_dinh,
        {r["ma_benh_nhan"]: r for r in tables["dim_benh_nhan"]})
    return out


# Trạng thái hồ sơ suy theo TUỔI của hồ sơ (số ngày kể từ khi ra viện) — không bốc
# ngẫu nhiên: hồ sơ ra viện hôm qua mà đã "CHẤP NHẬN" là mâu thuẫn với chính mốc
# thời gian của nó, và days-in-A/R tính ra số âm.
HO_SO_TUOI_CHUA_GUI = 4        # ≤ 4 ngày: kế toán còn đang hoàn thiện, CHƯA GỬI
HO_SO_TUOI_DANG_XU_LY = 14     # ≤ 14 ngày: đã gửi, BHXH chưa trả lời


def _icd_hop_le(rng, p, khoa, icd_theo_khoa, moi_icd):
    """Mã bệnh chính của khoa đó, LỌC THEO tuổi và giới bệnh nhân.

    Bản trước bốc thẳng trong danh mục của khoa (và rơi về TOÀN danh mục khi khoa
    không có mã nào), nên hồ sơ BHYT có "bệnh nhân NAM 2 tuổi — đẻ một thai bằng
    mổ lấy thai". Khoa giờ đã hợp với người bệnh, nhưng lọc thêm ở đây để hồ sơ
    LỊCH SỬ (bốc khoa tự do) không lách qua được.
    """
    ds = [m for m in (icd_theo_khoa.get(khoa) or moi_icd)
          if m not in ICD_CHI_NU or p["gioi_tinh"] == "Nữ"]
    ds = [m for m in ds if m not in ICD_SAN_KHOA or la_san_phu(p)]
    return rng.choice(ds or [m for m in moi_icd if m not in ICD_CHI_NU])


def _gen_ho_so_bhyt(rng, doi_tuong, dieu_tri, chi_dinh, giam_dinh, bn_theo_ma):
    """Hồ sơ BHYT — accumulating snapshot, một dòng đi qua 3 mốc.

    ĐI TỪ ĐỢT NỘI TRÚ CÓ THẬT TRƯỚC, rồi mới bù thêm hồ sơ lịch sử: hồ sơ của đợt
    thật mang đúng ngày vào/ra và đúng tổng chi cộng từ `fact_chi_dinh_dich_vu`,
    nên bảng "Hồ sơ BHYT đang xử lý" bấm vào là truy được tới từng dòng chi phí.
    Hồ sơ lịch sử chỉ để hai tỷ lệ (clean claim · denial) có mẫu số đủ lớn —
    dưới ~30 hồ sơ thì mỗi dòng đổi trạng thái là tỷ lệ nhảy vài phần trăm.
    """
    icd_theo_khoa = {}
    for ma, _ten, khoa in MA_BENH_ICD10:
        icd_theo_khoa.setdefault(khoa, []).append(ma)
    moi_icd = [ma for ma, _, _ in MA_BENH_ICD10]

    chi_theo_luot = {}
    for c in chi_dinh:
        if c["luot_dieu_tri_id"] != "":
            chi_theo_luot[int(c["luot_dieu_tri_id"])] = (
                chi_theo_luot.get(int(c["luot_dieu_tri_id"]), 0.0) + c["thanh_tien"])

    bn_bhyt = [ma for ma, dt in sorted(doi_tuong.items()) if dt == DT_BHYT]
    nguon = []      # (ma_benh_nhan, khoa, ngay_ra, tong_chi, luot)
    for r in dieu_tri:
        if doi_tuong[r["ma_benh_nhan"]] != DT_BHYT or not r["time_ra_vien"]:
            continue
        # Bỏ ca ra viện SAU ngày neo (M02 có vài ca như vậy — xem chú thích kẹp
        # trần ở phần ngày giường). Hồ sơ của một đợt chưa kết thúc thì mọi mốc
        # đối soát/gửi/nhận kết quả đều rơi vào tương lai, và days-in-A/R ra số âm.
        if datetime.fromisoformat(r["time_ra_vien"]).date() > ANCHOR:
            continue
        luot = int(r["luot_dieu_tri_id"])
        nguon.append((r["ma_benh_nhan"], r["ma_phong_ban"],
                      datetime.fromisoformat(r["time_ra_vien"]),
                      round(chi_theo_luot.get(luot, 0.0)), luot,
                      datetime.fromisoformat(r["time_nhap_vien_dt"])))
    while len(nguon) < SO_HO_SO_BHYT:
        bn = bn_bhyt[len(nguon) % len(bn_bhyt)]
        lui = rng.randint(1, HO_SO_LUI_NGAY)
        ra = at(ANCHOR - timedelta(days=lui), rng.randint(8, 16), 0)
        vao = ra - timedelta(days=rng.randint(2, 9))
        # Hồ sơ lịch sử cũng phải rơi vào khoa NHẬN ĐƯỢC bệnh nhân đó — bốc trong
        # cả 6 khoa thì có hồ sơ "bé 9 tuổi nằm khoa Sản".
        khoa = rng.choice(khoa_noi_tru_hop_le(bn_theo_ma[bn]))
        nguon.append((bn, khoa, ra, rng.randrange(3_000_000, 46_000_000, 100_000),
                      None, vao))
    nguon.sort(key=lambda x: x[2])

    rows = []
    da_co_ket_qua = 0        # đếm hồ sơ ĐÃ CÓ kết quả — mẫu số của nhịp từ chối
    for i, (bn, khoa, ra, tong_chi, luot, vao) in enumerate(nguon):
        tuoi = (ANCHOR - ra.date()).days
        # Đối soát diễn ra sau khi ra viện một ngày, NHƯNG KHÔNG QUÁ NGÀY NEO: hồ
        # sơ ra viện đúng hôm nay mà "đã đối soát ngày mai" thì mốc rơi vào tương
        # lai, và card RPA (neo theo ngày đối soát mới nhất) sẽ trỏ vào một ngày
        # chưa tồn tại. Ép về cuối ngày neo thay vì bỏ hồ sơ — hồ sơ vẫn có thật.
        # Trần là "BÂY GIỜ", không phải 17h ngày neo: 17h là cuối giờ hành chính của
        # một ngày mà đồng hồ bộ dữ liệu mới chỉ tới 12h — đối soát lúc đó chưa xảy ra.
        doi_soat = min(ra + timedelta(days=1, hours=rng.randint(0, 6)), ANCHOR_NOW)
        doi_soat = min(max(doi_soat, ra + timedelta(hours=1)), ANCHOR_NOW)
        if tuoi <= HO_SO_TUOI_CHUA_GUI:
            trang_thai, gui, tra_kq = TT_CHUA_GUI, None, None
        else:
            gui = doi_soat + timedelta(days=rng.randint(1, 3))
            cho = rng.randint(*NGAY_BHXH_TRA)
            if tuoi <= HO_SO_TUOI_DANG_XU_LY or (ANCHOR - gui.date()).days < cho:
                trang_thai, tra_kq = TT_DANG_XU_LY, None
            else:
                tra_kq = gui + timedelta(days=cho, hours=rng.randint(0, 8))
            # BHXH CHƯA trả kết quả thì hồ sơ vẫn ĐANG XỬ LÝ. Điều kiện ngay trên chỉ
            # so theo NGÀY nên bỏ lọt phần GIỜ cộng thêm: hồ sơ đủ ngày chờ nhưng mốc
            # trả rơi vào 19h–20h ngày neo, tức buổi tối chưa tới. Đo được 2 hồ sơ,
            # một trong đó còn mang trạng thái TU_CHOI — quyết định của cơ quan bảo
            # hiểm được ghi trước khi cơ quan đó trả lời.
            if tra_kq is not None and tra_kq > ANCHOR_NOW:
                trang_thai, tra_kq = TT_DANG_XU_LY, None
            if tra_kq is not None:
                # Nhịp từ chối đếm trên HỒ SƠ ĐÃ CÓ KẾT QUẢ, không trên chỉ số của
                # cả bảng: chỉ số chạy qua cả hồ sơ chưa gửi / đang xử lý, nên chỉ
                # cần một hồ sơ xê dịch nhánh là bội số rơi trượt và bộ seed KHÔNG
                # còn hồ sơ TỪ CHỐI nào — denial rate về 0 và không phân biệt được
                # với truy vấn hỏng. Đếm trên mẫu số thật thì mỗi 25 hồ sơ có kết
                # quả chắc chắn có 1 hồ sơ bị từ chối.
                da_co_ket_qua += 1
                trang_thai = (TT_TU_CHOI if da_co_ket_qua % CU_MOI_N_HO_SO_TU_CHOI == 0
                              else TT_CHAP_NHAN)
        # Lỗi RPA: hồ sơ bị TỪ CHỐI chắc chắn có lỗi, còn lại ~1/5. Ép thêm mấy hồ
        # sơ đối soát ĐÚNG HÔM NAY có lỗi — card "Sai lệch RPA" lọc theo ngày đối
        # soát hiện tại nên không ép thì nó ra 0 và trông như hỏng.
        co_loi = trang_thai == TT_TU_CHOI or i % 5 == 1
        loi, de_xuat, he_so_rui_ro = LOI_RPA[i % len(LOI_RPA)] if co_loi else ("", "", 0)
        rui_ro = round(tong_chi * he_so_rui_ro, -3) if co_loi else 0
        de_nghi = round(tong_chi * CO_CAU_CHI_TRA[DT_BHYT][0] - rui_ro, -3)
        rows.append({
            "ma_ho_so": f"BHYT-{ANCHOR.year % 100:02d}-{i + 1:04d}",
            "ma_benh_nhan": bn, "ma_phong_ban": khoa,
            "ma_benh_chinh": _icd_hop_le(rng, bn_theo_ma[bn], khoa, icd_theo_khoa, moi_icd),
            "doi_tuong_key": DT_BHYT,
            "ma_nhan_vien": giam_dinh[i % len(giam_dinh)],
            "luot_dieu_tri_id": "" if luot is None else luot,
            "time_vao_vien": iso(vao), "time_ra_vien": iso(ra),
            "tong_chi": float(tong_chi),
            "bhxh_de_nghi_tt": float(de_nghi),
            "bn_tu_tra": float(tong_chi - de_nghi),
            "kq_ra_soat": KQ_CAN_SUA if co_loi else KQ_OK,
            "so_tien_rui_ro": float(rui_ro) if co_loi else "",
            "loi_RPA": loi, "de_xuat": de_xuat,
            "time_doi_soat": iso(doi_soat),
            "time_gui_ho_so": iso(gui),
            # Hồ sơ bị từ chối là hồ sơ ĐÃ nộp lại — clean claim rate đếm đúng cột này.
            "lan_nop_dau": b(trang_thai != TT_TU_CHOI),
            "trang_thai_hien_tai": trang_thai,
            "time_BHXH_tra_ket_qua": iso(tra_kq)})

    # Ép đủ hồ sơ đối soát TRONG NGÀY NEO có lỗi RPA. Sửa trên các hồ sơ MỚI NHẤT
    # (chưa gửi) — đó đúng là những hồ sơ mà kế toán đang cầm trên tay hôm nay.
    # Chỉ lấy hồ sơ của đợt đã ra viện TRƯỚC ngày neo: hồ sơ ra viện đúng hôm nay
    # lúc 14h mà đối soát lúc 08h30 là đối soát trước khi bệnh nhân ra viện — bất
    # biến của `seed_check` bắt đúng chỗ này.
    ung_vien = [r for r in rows if r["trang_thai_hien_tai"] == TT_CHUA_GUI
                and r["time_ra_vien"][:10] < ANCHOR.isoformat()]
    for k, r in enumerate(ung_vien[-SO_HO_SO_LOI_HOM_NAY:]):
        loi, de_xuat, he_so = LOI_RPA[k % len(LOI_RPA)]
        rui_ro = round(r["tong_chi"] * he_so, -3)
        r.update({"time_doi_soat": iso(at(ANCHOR, 8 + k, 30)),
                  "kq_ra_soat": KQ_CAN_SUA, "so_tien_rui_ro": float(rui_ro),
                  "loi_RPA": loi, "de_xuat": de_xuat,
                  "bhxh_de_nghi_tt": float(
                      round(r["tong_chi"] * CO_CAU_CHI_TRA[DT_BHYT][0] - rui_ro, -3))})
        r["bn_tu_tra"] = float(r["tong_chi"] - r["bhxh_de_nghi_tt"])
    return rows


def _lam_phang_ca_mo(ca_mo, vat_tu):
    """Nở ca mổ ra thành 1 DÒNG / 1 VẬT TƯ — bảng phẳng theo yêu cầu chủ dự án.

    22 cột cấp ca được CHÉP LẠI y hệt trên từng dòng. Đây là chủ ý, không phải
    lỗi chuẩn hoá: spec muốn mọi thông tin ghim thẳng vào một bản ghi.

    ⚠️ Hệ quả: `ca_phau_thuat_id` KHÔNG còn duy nhất. Mọi câu đếm ca phải
    `count(DISTINCT ca_phau_thuat_id)`, mọi `sum()`/`avg()` trên cột cấp ca phải
    gộp về cấp ca trước — xem CTE `ca_mo` trong `m04/common/repository.py`.

    Ca KHÔNG dùng vật tư nào vẫn phải có ĐÚNG MỘT dòng với 3 cột vật tư rỗng,
    nếu không ca đó biến mất khỏi mọi thống kê.
    """
    theo_ca = {}
    for v in vat_tu:
        theo_ca.setdefault(v["ca_phau_thuat_id"], []).append(v)
    rows = []
    for ca in ca_mo:
        dung = theo_ca.get(ca["ca_phau_thuat_id"])
        if not dung:
            rows.append({**ca, "ma_vtth_phong_mo": "", "dvt": "", "so_luong_vtth": ""})
            continue
        for v in dung:
            rows.append({**ca,
                         "ma_vtth_phong_mo": v["ma_vat_tu"],
                         "dvt": v["dvt_ma"],
                         "so_luong_vtth": float(v["so_luong"])})
    return rows


# ── M09 · Nhân sự & Credentialing ────────────────────────────────────────────
#
# Danh mục loại chứng chỉ. `CCHN` là loại BẮT BUỘC — mọi nhân viên lâm sàng đều có
# đúng một tờ; các loại còn lại là chứng chỉ chuyên môn thêm, gắn theo vai trò để
# dữ liệu không vô lý (KTV xét nghiệm không có chứng chỉ gây mê hồi sức).
LOAI_CHUNG_CHI = [
    ("CCHN", "Chứng chỉ hành nghề"),
    ("ACLS", "Hồi sức tim mạch nâng cao"),
    ("BLS", "Hồi sức cơ bản"),
    ("KSNK", "Kiểm soát nhiễm khuẩn"),
    ("GMHS", "Gây mê hồi sức"),
    ("VH_CT", "Vận hành máy CT"),
    ("VH_XN", "Vận hành thiết bị xét nghiệm"),
]

# Chứng chỉ chuyên môn hợp lệ theo VAI TRÒ (ngoài CCHN ai cũng có).
CC_THEO_VAI_TRO = {
    "BS điều trị": ["ACLS", "BLS"],
    "BS phẫu thuật": ["ACLS", "KSNK"],
    "BS gây mê": ["GMHS", "ACLS"],
    "BS đọc": ["VH_CT"],
    "Điều dưỡng": ["BLS", "KSNK"],
    "KTV": ["VH_XN", "BLS"],
}

# 10 trạng thái làm việc theo spec. Cờ thứ ba = `la_vang_mat`.
#
# CHỈ BỐN TRẠNG THÁI TÍNH LÀ VẮNG MẶT: Nghỉ phép · Nghỉ ốm · Thai sản · Không
# lương. "Đào tạo (CME)" và "Công tác" thì KHÔNG — người đó vẫn đang làm việc cho
# viện, chỉ là không ở viện. "Off ca" cũng không: hết ca là trạng thái bình thường
# của lịch trực, gộp vào tỷ lệ nghỉ thì con số phình lên vô nghĩa.
TRANG_THAI_LAM_VIEC = [
    ("TT01", "Hành chính", False),
    ("TT02", "Đang trực", False),
    ("TT03", "Trực thường trú", False),
    ("TT04", "Nghỉ phép", True),
    ("TT05", "Nghỉ ốm", True),
    ("TT06", "Off ca", False),
    ("TT07", "Thai sản", True),
    ("TT08", "Không lương", True),
    ("TT09", "Đào tạo (CME)", False),
    ("TT10", "Công tác", False),
]

# Ca trực. CA_DEM vắt qua nửa đêm (giờ kết thúc < giờ bắt đầu) — xem `dim_ca_truc`.
CA_TRUC = [
    ("CA_SANG", "Ca sáng", "06:00", "14:00"),
    ("CA_CHIEU", "Ca chiều", "14:00", "22:00"),
    ("CA_DEM", "Ca đêm", "22:00", "06:00"),
]

# Định mức CME. 48 giờ / 2 năm theo TT 22/2013/TT-BYT — con số spec ghi ở phần
# fact. Bảng tổng quan của spec lại ghi "CME (giờ/60)" và tab CME nói "5 năm":
# ba con số cho một chỉ số, nên định mức là CỘT DỮ LIỆU chứ không phải hằng số
# trong code (xem docstring `FactCmeTichLuy`). Seed theo con số CÓ CĂN CỨ PHÁP LÝ.
CME_DINH_MUC_GIO = 48

# Số tháng lịch sử của hai fact hạt tháng, và số ngày lịch sử của lịch trực.
KY_KPI_THANG = 6
NGAY_CA_TRUC = 30


def _thang_key(d: date, lui: int = 0) -> int:
    """YYYYMM của tháng chứa `d`, lùi `lui` tháng."""
    tong = d.year * 12 + (d.month - 1) - lui
    return (tong // 12) * 100 + (tong % 12) + 1


def gen_nhan_su(rng, tables) -> dict[str, list[dict]]:
    """4 dim + 3 fact của M09, dựng trên ĐÚNG 56 nhân viên của `dim_nhan_vien`.

    KHÔNG tự bịa nhân viên hay khoa: mọi `ma_nhan_vien` / `ma_phong_ban` ở đây đều
    lấy từ dim đã sinh, nên bảng "Giám sát tuân thủ" join được sang khoa thật và
    số nhân sự của M09 khớp số bác sĩ mà M01–M04 gán vào lượt khám / ca mổ.

    RNG RIÊNG (`seed + 50`) như M10 và M06, và vì cùng lý do: dùng chung chuỗi
    ngẫu nhiên thì sửa một dòng ở M01–M07 cũng làm xê dịch toàn bộ CSV của M09 và
    diff không còn đọc được.

    PHÂN BỐ NGÀY HẾT HẠN LÀ CÓ CHỦ Ý, không rải đều: cửa sổ cảnh báo 90 ngày của
    spec phải có dòng rơi vào, và phải có cả dòng ĐÃ QUÁ HẠN — nếu không thì ba
    nhánh trạng thái (Còn hạn / Sắp hết hạn / Quá hạn) không bao giờ được chạy thử
    trên dữ liệu thật, và nhánh sai sẽ chỉ lộ ra ở môi trường của khách.
    """
    out: dict[str, list[dict]] = {}

    out["dim_loai_chung_chi"] = [{"ma_loai": m, "ten_loai": t} for m, t in LOAI_CHUNG_CHI]
    out["dim_trang_thai_lam_viec"] = [
        {"ma_trang_thai": m, "ten_trang_thai": t, "la_vang_mat": b(v)}
        for m, t, v in TRANG_THAI_LAM_VIEC]
    out["dim_ca_truc"] = [
        {"ma_ca_truc": m, "ten_ca": t, "gio_bat_dau": bd, "gio_ket_thuc": kt}
        for m, t, bd, kt in CA_TRUC]

    nhan_vien = tables["dim_nhan_vien"]

    # ── dim_chung_chi_hanh_nghe ──────────────────────────────────────────────
    # Mỗi người 1 CCHN + 0–2 chứng chỉ chuyên môn hợp lệ với vai trò.
    chung_chi: list[dict] = []
    for idx, nv in enumerate(nhan_vien):
        ma_nv = nv["ma_nhan_vien"]
        loai_them = CC_THEO_VAI_TRO.get(nv["vai_tro"], ["BLS"])
        so_them = rng.choice([0, 1, 1, 2])
        for ma_loai in ["CCHN"] + loai_them[:so_them]:
            # Rải hạn theo VỊ TRÍ trong danh sách chứ không bốc hoàn toàn ngẫu
            # nhiên, để luôn có đủ cả ba nhánh trạng thái với mọi hạt giống:
            #   idx % 17 == 0  → ĐÃ QUÁ HẠN (âm ngày)
            #   idx % 7  == 0  → rơi trong cửa sổ 90 ngày
            #   còn lại        → còn hạn xa
            if idx % 17 == 0:
                con_lai = -rng.randint(5, 120)
            elif idx % 7 == 0:
                con_lai = rng.randint(3, 89)
            else:
                con_lai = rng.randint(120, 1800)
            het_han = ANCHOR + timedelta(days=con_lai)
            cap = het_han - timedelta(days=rng.choice([1825, 1826, 3650]))
            chung_chi.append({
                "id_chung_chi": f"CC-{ma_nv}-{ma_loai}",
                "ma_nhan_vien": ma_nv,
                "ma_loai_chung_chi": ma_loai,
                "ma_so_chung_chi": f"{rng.randint(100000, 999999)}/{ma_loai}-BYT",
                "ngay_cap": cap.isoformat(),
                "ngay_het_han": het_han.isoformat(),
                # Một vài tờ bị thu hồi/đình chỉ dù NGÀY còn hạn — đúng trường hợp
                # mà cờ này sinh ra để ghi nhận, và là thứ khiến phép lọc "còn
                # hạn" không được suy từ mỗi ngày hết hạn.
                "co_con_hieu_luc": b(not (idx % 23 == 0 and ma_loai != "CCHN")),
            })
    out["dim_chung_chi_hanh_nghe"] = chung_chi

    # ── fact_kpi_van_hanh: 56 người × 6 tháng ────────────────────────────────
    kpi: list[dict] = []
    for lui in range(KY_KPI_THANG):
        tk = _thang_key(ANCHOR, lui)
        for idx, nv in enumerate(nhan_vien):
            # Mục tiêu KHÔNG đồng loạt 100: khối lâm sàng 100, khối hỗ trợ 95.
            # Có hai mức thì service buộc phải đọc cột thay vì chia cho hằng số.
            muc_tieu = 95.0 if nv["vai_tro"] in ("Kế toán viện phí", "Giám định BHYT") else 100.0
            dat = round(rng.uniform(62, 99), 1)
            # Tháng gần nhất mới rải trạng thái vắng mặt; các tháng cũ đã chốt sổ
            # nên phần lớn là Hành chính.
            #
            # ⚠️ KHÔNG rải vòng tròn qua cả 10 trạng thái. Bản đầu làm vậy
            # (`TRANG_THAI_LAM_VIEC[idx % 10]`) và vì 4/10 trạng thái là vắng mặt,
            # thẻ "Đang nghỉ/phép" ra 22/56 = 39,3% lực lượng — một con số không
            # bệnh viện nào có, và người xem demo sẽ kết luận là hệ thống hỏng chứ
            # không phải dữ liệu mẫu xấu. Tỷ lệ nghỉ thực tế 5–10%, nên ở đây gài
            # đúng 5 người vắng mặt (8,9%) bằng ba mốc chia hết, còn lại bốc theo
            # TRỌNG SỐ giữa các trạng thái đang làm việc.
            if lui == 0:
                if idx % 19 == 3:
                    tt = "TT04"                      # Nghỉ phép — 3 người
                elif idx == 26:
                    tt = "TT05"                      # Nghỉ ốm   — 1 người
                elif idx == 44:
                    tt = "TT07"                      # Thai sản  — 1 người
                else:
                    tt = rng.choices(
                        ["TT01", "TT02", "TT03", "TT06", "TT09", "TT10"],
                        weights=[40, 20, 8, 20, 7, 5], k=1)[0]
            else:
                tt = rng.choice(["TT01", "TT01", "TT02", "TT06"])
            kpi.append({
                "thang_key": tk,
                "ma_nhan_vien": nv["ma_nhan_vien"],
                "ma_phong_ban": nv["ma_khoa"],
                "kpi_phan_tram": dat,
                "kpi_muc_tieu": muc_tieu,
                "ma_trang_thai_hoat_dong": tt,
            })
    out["fact_kpi_van_hanh"] = kpi

    # ── fact_cme_tich_luy: 56 người × tháng gần nhất ─────────────────────────
    # MỘT KỲ duy nhất (tháng mới nhất) chứ không 6 kỳ như KPI: CME là số TÍCH LUỸ
    # trong chu kỳ 2 năm, không phải chỉ số đo lại mỗi tháng. Sinh nhiều kỳ thì
    # phải bảo đảm chúng đơn điệu tăng, mà bộ seed không có gì cưỡng chế điều đó —
    # một kỳ giảm so với kỳ trước là "tích luỹ" mất nghĩa.
    tk_moi = _thang_key(ANCHOR)
    cme: list[dict] = []
    for idx, nv in enumerate(nhan_vien):
        ma_nv = nv["ma_nhan_vien"]
        # Rải theo vị trí để đủ cả ba ngưỡng màu của spec (đỏ <50% · vàng 50–99%
        # · xanh =100%), cùng lý do với ngày hết hạn chứng chỉ ở trên.
        if idx % 11 == 0:
            gio = rng.randint(6, 23)                      # < 50%
        elif idx % 5 == 0:
            gio = CME_DINH_MUC_GIO + rng.randint(0, 12)   # đã đạt/vượt
        else:
            gio = rng.randint(24, CME_DINH_MUC_GIO - 1)   # 50–99%
        cap_dt = ANCHOR - timedelta(days=rng.randint(30, 700))
        cme.append({
            "thang_key": tk_moi,
            "ma_nhan_vien": ma_nv,
            "id_chung_chi_hanh_nghe": f"CC-{ma_nv}-CCHN",
            "dinh_muc_gio": CME_DINH_MUC_GIO,
            "so_gio_tich_luy": gio,
            "so_hieu_cc_dt": f"DT{rng.randint(10000, 99999)}",
            "ngay_cap_cc_dt": cap_dt.isoformat(),
        })
    out["fact_cme_tich_luy"] = cme

    # ── fact_ca_truc_khoa_ngay: 7 khoa × 3 ca × 30 ngày ──────────────────────
    # `so_thieu` = định biên − đã phân công, KHÔNG kẹp âm: phân công thừa người là
    # chuyện có thật và cột này chính là chỗ ghi nhận nó (xem TABLE_SPECS).
    ca_truc: list[dict] = []
    for lui in range(NGAY_CA_TRUC):
        ngay = ANCHOR - timedelta(days=lui)
        for ma_kh, _ten, loai in DEPTS:
            for ma_ca, _tc, _bd, _kt in CA_TRUC:
                # Khoa ngoại trú không trực đêm — không sinh dòng, khác hẳn với
                # sinh dòng định biên 0. Không có ca thì không có gì để thiếu.
                if loai == "Ngoại trú" and ma_ca == "CA_DEM":
                    continue
                dinh_bien = 3 if loai == "Cấp cứu" else rng.choice([2, 2, 3])
                thieu = rng.choices([0, 0, 0, 0, 1, 1, 2, -1], k=1)[0]
                da_phan = dinh_bien - thieu
                ca_truc.append({
                    "ngay_key": dkey(ngay),
                    "ma_phong_ban": ma_kh,
                    "ma_ca_truc": ma_ca,
                    "so_dinh_bien": dinh_bien,
                    "so_da_phan_cong": da_phan,
                    "so_thieu": thieu,
                })
    out["fact_ca_truc_khoa_ngay"] = ca_truc
    return out


def build(seed: int) -> dict[str, list[dict]]:
    """Dựng cả 38 bảng từ MỘT dân số 50 bệnh nhân.

    Thứ tự gọi = thứ tự nghiệp vụ, và mỗi bước ĐỌC KẾT QUẢ bước trước:
        dân số → hành trình (M01·M02·M03·M04) → vật tư (từ ca mổ)
               → kho M07 (tồn trừ đúng phần vật tư đã tiêu hao)
    Không bảng nào tự bịa bệnh nhân/khoa/bác sĩ riêng, nên mọi khoá ngoại đều
    trỏ tới một dòng có thật và mọi con số đối chiếu chéo được.
    """
    rng = random.Random(seed)
    tables = gen_dims(rng)
    beds = _beds()

    pop = gen_population(tables)
    # MỘT sổ lịch phòng mổ dùng chung cho cả ca của đợt nội trú lẫn ca lịch sử —
    # hai bộ sinh mà mỗi bộ một sổ thì ca của bộ này vẫn chồng giờ ca của bộ kia.
    lich_mo = LichMo()
    hj = gen_hanh_trinh(rng, tables, pop, beds, lich_mo)
    bs_theo_khoa = bs_dieu_tri_theo_khoa(tables)

    # `is_su_dung` khớp ĐÚNG tập giường có sự kiện nằm chưa đóng — BOR của M02
    # đếm theo cách này, lệch là ra số sai.
    tables["dim_giuong_benh"] = [
        {"ma_giuong_benh": g["ma"], "ma_buong": g["buong"], "loai_giuong": g["loai"],
         "is_su_dung": b(g["ma"] in hj["giuong_dang_dung"])} for g in beds]
    # `dim_vat_tu` = tập con VTYT của danh mục kho — MỘT bộ mã cho cả M04 lẫn M07.
    tables["dim_vat_tu"] = [
        {"ma_vat_tu": m, "ten_vat_tu": t, "nhom_vat_tu": nh, "dvt_ma": dv}
        for m, t, _, _, nh, dv in VTYT]

    ca_mo = hj["ca_mo"] + gen_lich_su_mo(
        rng, lich_mo, pop, _vai(tables, "BS phẫu thuật"), _vai(tables, "BS gây mê"),
        _vai(tables, "Điều dưỡng"), _vai(tables, "KTV"))

    tables["fact_kham_chua_benh"] = gen_lich_su(rng, tables, pop, bs_theo_khoa) + hj["kcb"]
    tables["fact_dieu_tri"] = hj["dieu_tri"]
    tables["fact_giuong_thay_doi"] = hj["su_kien"]
    tables["fact_giuong_hang_ngay_snapshot"] = gen_snapshot_giuong(
        beds, hj["dieu_tri"], hj["giuong_dang_dung"])
    tables["fact_ket_qua_xn"] = hj["kq_xn"]
    tables["fact_cdha"] = hj["cdha"]
    tables["fact_pacs_storage"] = gen_pacs(rng)
    vat_tu = gen_vat_tu(rng, ca_mo)
    tables["fact_vat_tu_phau_thuat"] = vat_tu
    # BẢNG PHẲNG: header ca mổ nở theo vật tư. Phải đặt SAU gen_vat_tu.
    tables["fact_phau_thuat"] = _lam_phang_ca_mo(ca_mo, vat_tu)
    tables.update(gen_kho(rng, ca_mo, tables["fact_vat_tu_phau_thuat"]))
    # M10 KHÔNG đọc kết quả bước nào ở trên — chất lượng/ATNB là dữ liệu do phòng
    # QLCL và phòng KSNK NỘP theo kỳ, không suy ra được từ lượt khám hay ca mổ.
    # Chỗ duy nhất nối với phần còn lại là MÃ KHOA (`DEPTS`): sự cố và giám sát
    # nhiễm khuẩn đều gắn vào khoa có thật, nên bảng "theo khoa" join được.
    #
    # RNG RIÊNG (`seed + 10`), không dùng chung `rng` ở trên: bộ sinh dùng chung
    # một chuỗi ngẫu nhiên thì sửa bất kỳ dòng nào ở M01–M07 cũng làm XÊ DỊCH toàn
    # bộ 9 file CSV của M10 — diff hàng nghìn dòng không liên quan tới thay đổi
    # đang làm, và người review không còn cách nào biết cái gì thật sự đổi.
    tables.update(gen_chat_luong(random.Random(seed + 10)))
    # M06 CHẠY SAU CÙNG và là bảng DUY NHẤT đọc lại gần như mọi fact ở trên: mỗi
    # dòng thu tiền phải truy ngược được về một lượt khám / xét nghiệm / ca mổ /
    # ngày giường có thật. Vì thế nó phải đứng sau `fact_kham_chua_benh`,
    # `fact_ket_qua_xn`, `fact_cdha`, `fact_vat_tu_phau_thuat` và `fact_dieu_tri`.
    #
    # RNG RIÊNG (`seed + 30`), cùng lý do với M10: sửa một dòng ở M01–M07 mà làm
    # xê dịch cả 9 file CSV của M06 thì diff không còn đọc được. Hệ quả đã chấp
    # nhận: doanh thu VẪN đổi khi hoạt động đổi (đó là chủ ý), chỉ có phần bốc
    # ngẫu nhiên là ổn định.
    tables.update(gen_tai_chinh(random.Random(seed + 30), tables, pop, beds, ca_mo))
    # M09 đọc DUY NHẤT `dim_nhan_vien` (và `DEPTS`) — nhân sự là dữ liệu hồ sơ,
    # không suy ra được từ lượt khám hay ca mổ. Nhờ vậy nó chạy được ở bất kỳ đâu
    # sau `gen_dims`, đặt cuối cho khớp thứ tự module.
    #
    # RNG RIÊNG (`seed + 50`), cùng lý do với M10 và M06: sửa một dòng ở M01–M07
    # mà làm xê dịch cả 7 file CSV của M09 thì diff không còn đọc được.
    tables.update(gen_nhan_su(random.Random(seed + 50), tables))
    return tables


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
    # Kho thuốc & VTYT (M07). Hai bảng phân nhóm + dim_kho đứng TRƯỚC
    # dim_thuoc_vtyt: LOAD_ORDER của seed_reset lấy đúng thứ tự dict này, mà
    # dim_thuoc_vtyt FK sang cả ba.
    "dim_phan_nhom_abc": ["ma_nhom_ABC", "mo_ta_nhom_ABC"],
    "dim_phan_nhom_ven": ["ma_nhom_VEN", "mo_ta_nhom_VEN"],
    "dim_kho": ["ma_kho", "ten_kho"],
    "dim_thuoc_vtyt": ["ma_thuoc_vtyt", "ten_thuoc_vtyt", "ten_hoat_chat", "ma_duong_dung",
                       "duong_dung", "ham_luong", "so_dang_ky", "don_vi_tinh", "ma_nhom_byt",
                       "phan_loai", "co_dau_thau", "so_qd_thau", "so_luong_thau",
                       "don_gia_thau", "sl_ton_min", "ma_nhom_ABC", "ma_nhom_VEN"],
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
        "phu_me_1", "phu_me_2", "dieu_duong", "ma_tt_tai_bien", "ma_tinh_trang_tv", "ngay_key",
        # Vật tư tiêu hao — 3 cột làm bảng này thành PHẲNG (đổi hạt 28/07/2026).
        # `ca_vtth_id` KHÔNG có ở đây: khoá ghép, ingest tự dựng.
        "ma_vtth_phong_mo", "dvt", "so_luong_vtth"],
    # Không có cột ngày — ngày lấy qua join ca_phau_thuat_id (xem silver.TABLE_SPECS).
    "fact_vat_tu_phau_thuat": ["vat_tu_ca_mo_id", "ca_phau_thuat_id", "ma_vat_tu",
                               "ten_vat_tu", "so_luong", "dvt_ma"],
    # `id_ton_kho` KHÔNG có ở đây: khoá ghép, ingest tự dựng từ
    # (ngay_key, ma_kho, ma_thuoc_vtyt, so_lo) — gửi lên sẽ lệch sau khi tịnh tiến ngày.
    "fact_ton_kho_snapshot": ["ngay_key", "ma_thuoc_vtyt", "ma_kho", "so_lo",
                              "han_su_dung", "sl_ton_kho"],
    # Chất lượng & ATNB (M10). `dim_phan_tieu_chi_cl` đứng TRƯỚC
    # `dim_tieu_chi_chat_luong` vì tiêu chí FK sang phần — LOAD_ORDER của
    # seed_reset lấy đúng thứ tự dict này.
    "dim_loai_su_co": ["id_loai_su_co", "ma_loai_su_co", "loai_su_co_decs"],
    "dim_trang_thai_rca": ["ma_trang_thai", "mo_ta_trang_thai_RCA", "la_da_dong"],
    "dim_phan_tieu_chi_cl": ["id_phan_tieu_chi", "ma_phan", "ten_phan", "so_tieu_chi"],
    "dim_tieu_chi_chat_luong": ["id_tieu_chi", "ma_tieu_chi", "ten_tieu_chi", "ma_phan",
                                "ma_chuong", "ten_chuong", "diem_toi_da",
                                "phien_ban_bo_tieu_chi", "la_tieu_chi_dac_thu"],
    "dim_ky_danh_gia": ["id_ky_danh_gia", "ma_ky", "ten_ky", "loai_ky", "nam", "so_ky",
                        "ngay_bat_dau", "ngay_ket_thuc"],
    "dim_chi_tieu_ksnk": ["id_chi_tieu_ksnk", "ma_chi_tieu_ksnk", "ten_chi_tieu_ksnk",
                          "nhom_chi_tieu", "ten_tu_so", "ten_mau_so", "he_so_quy_doi",
                          "don_vi_tinh", "nguong_khuyen_cao_who", "nguong_noi_bo",
                          "chieu_tot"],
    "fact_su_co_y_khoa": ["id_su_co", "phan_loai_su_co", "ma_loai_su_co",
                          "ma_trang_thai_RCA", "ma_phong_ban", "mo_ta_su_co",
                          "time_ghi_nhan_su_co", "time_deadline_xu_ly"],
    # `id_ket_qua_danh_gia` / `id_giam_sat` KHÔNG có ở đây: khoá ghép, ingest tự
    # dựng từ (ma_ky, ma_tieu_chi, ma_phong_ban) và (ma_ky, ma_chi_tieu_ksnk,
    # ma_phong_ban) — cùng cơ chế `fact_ton_kho_snapshot`.
    "fact_danh_gia_tieu_chi_chat_luong": ["ma_ky", "ma_tieu_chi", "ma_phan",
                                          "ma_phong_ban", "diem_danh_gia", "co_du_lieu",
                                          "ban_ghi_hieu_luc", "nguon_du_lieu", "ghi_chu"],
    "fact_giam_sat_nhiem_khuan": ["ma_ky", "ma_chi_tieu_ksnk", "ma_phong_ban",
                                  "so_ca_nhiem_khuan", "so_ngay_nguy_co", "ty_le",
                                  "nguong_ap_dung", "dat_nguong", "diem_danh_gia",
                                  "ghi_chu"],
    # Tài chính (M06). `dim_doi_tuong_thanh_toan` đứng TRƯỚC `dim_dot_dieu_tri`
    # (SCD2 FK sang nó) — LOAD_ORDER của seed_reset lấy đúng thứ tự dict này.
    # `dim_dot_dieu_tri` còn FK sang `fact_dieu_tri` của M02, nhưng đó là fact nên
    # nạp sau; ingest không kiểm khoá ngoại nên thứ tự đó không chặn gì, chỉ cần
    # nhớ khi đọc dữ liệu vừa nạp một nửa.
    "dim_doi_tuong_thanh_toan": ["doi_tuong_key", "ten_doi_tuong", "nhom"],
    "dim_dich_vu_vien_phi": ["ma_dich_vu", "ten_dich_vu", "loai_dich_vu",
                             "don_gia_chuan"],
    "dim_ma_benh_icd10": ["ma_benh_ICD10", "ma_benh_ICD10_ten"],
    "dim_trang_thai_hs_bhyt": ["ma_trang_thai_BHYT", "mo_ta_trang_thai",
                               "la_ket_qua_cuoi"],
    # `dot_dieu_tri_key` KHÔNG có ở đây: khoá ghép (luot_dieu_tri_id, hieu_luc_tu),
    # ingest tự dựng — cùng cơ chế `fact_ton_kho_snapshot`.
    "dim_dot_dieu_tri": ["luot_dieu_tri_id", "benh_nhan_key", "ngay_vao",
                         "doi_tuong_key", "doi_tuong_hien_hanh", "hieu_luc_tu",
                         "hieu_luc_den", "is_current"],
    "fact_chi_dinh_dich_vu": ["id_chi_dinh", "date_key", "time_key", "ma_benh_nhan",
                              "ma_dich_vu", "ma_phong_ban", "ma_nhan_vien",
                              "doi_tuong_key", "luot_dieu_tri_id", "so_luong",
                              "don_gia", "thanh_tien", "trang_thai"],
    "fact_thu_ngan": ["id_thu_ngan", "date_key", "time_key", "ma_benh_nhan",
                      "ma_dich_vu", "ma_phong_ban", "ma_nhan_vien", "doi_tuong_key",
                      "luot_dieu_tri_id", "time_vao_vien", "time_ra_vien", "so_phieu",
                      "loai_phieu", "thanh_tien", "bhyt_tra", "bh_tu_tra", "bn_tra",
                      "bncct", "bntt", "la_doanh_thu"],
    "fact_ra_soat_ho_so_bhyt": ["ma_ho_so", "ma_benh_nhan", "ma_phong_ban",
                                "ma_benh_chinh", "doi_tuong_key", "ma_nhan_vien",
                                "luot_dieu_tri_id", "time_vao_vien", "time_ra_vien",
                                "tong_chi", "bhxh_de_nghi_tt", "bn_tu_tra",
                                "kq_ra_soat", "so_tien_rui_ro", "loi_RPA", "de_xuat",
                                "time_doi_soat", "time_gui_ho_so", "lan_nop_dau",
                                "trang_thai_hien_tai", "time_BHXH_tra_ket_qua"],
    # `id_ke_hoach` KHÔNG có ở đây: khoá ghép (thang_key, ma_phong_ban).
    "fact_ke_hoach_doanh_thu": ["thang_key", "ma_phong_ban", "ke_hoach_doanh_thu"],
    # Nhân sự & Credentialing (M09). Ba fact KHÔNG có cột khoá đầu
    # (`id_kpi_van_hanh` / `id_cme_tich_luy` / `id_ca_truc_khoa`): cả ba dùng khoá
    # ghép nên ingest tự dựng — gửi lên sẽ lệch sau khi loader tịnh tiến ngày,
    # đúng cái bẫy `fact_pacs_storage.snapshot_key` ghi ở đầu khối này.
    "dim_loai_chung_chi": ["ma_loai", "ten_loai"],
    "dim_trang_thai_lam_viec": ["ma_trang_thai", "ten_trang_thai", "la_vang_mat"],
    "dim_ca_truc": ["ma_ca_truc", "ten_ca", "gio_bat_dau", "gio_ket_thuc"],
    "dim_chung_chi_hanh_nghe": ["id_chung_chi", "ma_nhan_vien", "ma_loai_chung_chi",
                                "ma_so_chung_chi", "ngay_cap", "ngay_het_han",
                                "co_con_hieu_luc"],
    "fact_kpi_van_hanh": ["thang_key", "ma_nhan_vien", "ma_phong_ban",
                          "kpi_phan_tram", "kpi_muc_tieu", "ma_trang_thai_hoat_dong"],
    "fact_cme_tich_luy": ["thang_key", "ma_nhan_vien", "id_chung_chi_hanh_nghe",
                          "dinh_muc_gio", "so_gio_tich_luy", "so_hieu_cc_dt",
                          "ngay_cap_cc_dt"],
    "fact_ca_truc_khoa_ngay": ["ngay_key", "ma_phong_ban", "ma_ca_truc",
                               "so_dinh_bien", "so_da_phan_cong", "so_thieu"],
}


def check_against_silver() -> list[str]:
    """Đối chiếu COLUMNS với silver.TABLE_SPECS.

    Thay pyarrow bằng stub khi máy chưa cài (venv dev không có), y hệt cách
    `tools/check_ingest_contract.py` làm và vì cùng một lý do: ở đây chỉ đọc TÊN
    cột, không đụng tới kiểu. Một chốt chặn chỉ chạy được trong container thì
    không chặn được gì lúc đang sửa code.
    """
    import sys
    import types

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    try:
        import pyarrow  # noqa: F401
    except ImportError:
        _pa = types.ModuleType("pyarrow")
        for _n in ("string", "bool_", "int32", "int64", "float64", "date32"):
            setattr(_pa, _n, (lambda n: lambda: n)(_n))
        _pa.timestamp = lambda u: f"timestamp[{u}]"
        _pa.field = lambda *a, **k: None
        _pa.schema = lambda *a, **k: None
        sys.modules["pyarrow"] = _pa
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
        print(f"OK — {len(COLUMNS)} bảng khớp cột với silver." if not problems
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
