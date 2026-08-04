#!/usr/bin/env python3
"""Simulator "chương trình đang chạy" — sinh nghiệp vụ giả rồi ingest vào 14 bảng
FACT của M01·M02·M03·M04·M06·M07·M10 qua ĐÚNG API ingest, để dashboard trông như
đang chạy thật.

KHÔNG GHI BẢNG DIM NÀO. Mọi mã bệnh nhân / bác sĩ / giường / phòng mổ / vật tư /
mặt hàng kho đều LẤY TỪ `seed/*.csv` có sẵn — tức là đúng danh mục mà `make
seed-reset` đã nạp. Danh mục đứng yên, chỉ có fact chảy thêm, giống hệ thống thật.

Mô phỏng DÒNG CHẢY chứ không chỉ cộng số: mỗi tick hoặc MỞ một việc mới, hoặc đẩy
một việc đang dở tiến 1 bước (re-POST cùng PK — ingest upsert nên cập nhật, không
nhân đôi). Nhờ vậy các KPI "đang chờ / đang thực hiện / TAT trung bình" biến động
như hàng đợi thật.

╔══════════════════════════════════════════════════════════════════════════════╗
║ NGUYÊN TẮC SỐ MỘT — MỘT BỆNH NHÂN, MỘT HÀNH TRÌNH                            ║
╚══════════════════════════════════════════════════════════════════════════════╝

Module dưới CHỈ SINH TỪ SỰ KIỆN của module trên. Không hàm nào được tự bốc một
bệnh nhân ngẫu nhiên rồi dựng việc cho họ.

    M01 đăng ký → khám → CHỈ ĐỊNH CLS ─────────────┐
                                                   ├→ M03 phiếu XN / CĐHA có thật
                          (M03 trả KQ) ────────────┘   (mốc chảy NGƯỢC lên lượt khám)
    M01 chốt "cần nhập viện" → hàng chờ ──────────→ M02 nhận giường, tạm ứng
    M02 đang nằm ─────────────────────────────────→ M04 chỉ mổ người đang có giường
    Mọi việc ĐÃ LÀM ──────────────────────────────→ fact_chi_dinh_dich_vu (chi phí)
    Chi phí ─────────→ M06 phiếu thu (ngoại trú thu ngay · nội trú quyết toán)
    M02 ra viện ─────→ M06 hồ sơ BHYT của ĐÚNG đợt đó → gửi BHXH → có kết quả
    M04 vật tư đã dùng · M01/M02 thuốc đã kê ─────→ M07 trừ tồn ĐÚNG mặt hàng đó
    M04 tai biến ────────────────────────────────→ M10 sự cố y khoa tương ứng

VÌ SAO PHẢI VẬY (bản trước KHÔNG như vậy và đã sai đúng ở đây): bản trước có 7 hàm
tick độc lập, mỗi hàm tự `random.choice(PATIENTS)`. Hệ quả đo được: bệnh nhân nhập
viện chưa từng khám, ca mổ của người không có giường, phiếu thu cho dịch vụ không
ai thực hiện, hồ sơ BHYT không trỏ về đợt điều trị nào, kho trừ vật tư khác thứ ca
mổ vừa dùng, và — vì danh mục chỉ có 50 người trong khi các trần hàng đợi cộng lại
vượt 100 chỗ — cùng một bệnh nhân vừa nằm hai giường vừa đang mổ vừa xếp hàng khám.
Không câu SQL nào sai; dữ liệu sai từ lúc sinh. `_o_dau` (sổ trung tâm) và các mối
nối ở trên là thứ chặn điều đó.

Đây cũng đúng là cách `seed_build.py` dựng bộ nền — xem `gen_hanh_trinh`: "mọi fact
của M01→M04 đều sinh RA TỪ bảng kịch bản, nên bệnh nhân đang chờ CLS ở M01 CHẮC
CHẮN có dòng trong fact_ket_qua_xn". Simulator nay theo cùng một luật, chỉ khác là
sinh theo thời gian thực.

KIỂM CHỨNG — đừng tin, hãy chạy:

    python tools/sim_check.py            # 22 bất biến liên thông, đọc qua Trino
    make sim-check-60                    # y hệt, trỏ sang máy .60

Bộ kiểm đó bắt đúng loại lỗi mà mắt không thấy: đợt nội trú không truy được về lượt
khám, doanh thu không ứng với dịch vụ nào, bệnh nhân ở hai chỗ cùng lúc, hồ sơ BHYT
trỏ vào đợt không tồn tại.

╔══════════════════════════════════════════════════════════════════════════════╗
║ HƯỚNG DẪN CHẠY (đọc lại lúc nào cũng được)                                    ║
╚══════════════════════════════════════════════════════════════════════════════╝

Có HAI công cụ mock, dùng cho hai mục đích khác nhau — thường chạy nối tiếp:

  1) make seed-reset     → nạp BỘ NỀN CỐ ĐỊNH cho cả 33 bảng (chạy 1 lần).
  2) tools/simulator.py  → giả "đang chạy" REALTIME cho HÔM NAY (vòng lặp).

Điều kiện trước khi chạy:
  • Serving API (hdos-serving) đang chạy — mặc định cổng 8000. Đổi địa chỉ qua
    env SIM_API_BASE.
  • Đã chạy `make seed-reset` TRƯỚC (simulator móc vào danh mục của bộ seed; chưa
    seed thì mọi FK treo và màn hình vẫn trống).
  • Chạy bằng `python3` hệ thống cũng được — vòng lặp chỉ dùng thư viện chuẩn.
    Riêng `--cleanup` cần gói `trino` (có sẵn trong `.venv`).

──────────────────────────────────────────────────────────────────────────────
BƯỚC 1 — Đổ nền bằng bộ seed cố định (chạy 1 lần)
──────────────────────────────────────────────────────────────────────────────
    make seed-reset-dry     # xem trước sẽ xoá/nạp gì
    make seed-reset         # XOÁ SẠCH raw + silver (33 bảng) rồi nạp lại

──────────────────────────────────────────────────────────────────────────────
BƯỚC 2 — Giả "đang chạy" realtime cho HÔM NAY bằng simulator.py (file này)
──────────────────────────────────────────────────────────────────────────────
    cd kafka-flink/hdos-serving

    python3 tools/simulator.py                    # vòng lặp ~30s/tick, Ctrl+C để dừng
    python3 tools/simulator.py --once             # 1 tick cho MỖI module rồi thoát
    python3 tools/simulator.py --burst 200        # chạy dồn 200 tick, không ngủ
    python3 tools/simulator.py --cleanup          # xoá dữ liệu do simulator tạo

    # Đổi cấu hình bằng biến môi trường, ví dụ:
    SIM_API_BASE=http://192.168.100.60:8000 SIM_INTERVAL_SECONDS=10 \
    SIM_MODULES=m01,m03 python3 tools/simulator.py

`--burst N` là cách nhanh nhất để "có dữ liệu hôm nay ngay": chạy dồn N tick
không nghỉ, mỗi tick vẫn đóng dấu thời gian THẬT lúc chạy nên tất cả rơi vào hôm
nay. Muốn vừa dồn vừa chạy tiếp thì `--burst N` xong bật lại vòng lặp thường.

──────────────────────────────────────────────────────────────────────────────
CÁI GÌ ĐƯỢC SINH RA (14 bảng fact)
──────────────────────────────────────────────────────────────────────────────
  M01  fact_kham_chua_benh          chờ khám → đang khám → chờ CLS → nhận KQ →
                                    kê đơn → hoàn thành (đủ 6 ô của care_status)
  M02  fact_dieu_tri                nhập viện TỪ HÀNG CHỜ của M01 → (đổi giường) → ra viện
       fact_giuong_thay_doi         gán / đổi / giải phóng giường
       fact_giuong_hang_ngay_snapshot  cập nhật ô (giường × hôm nay) bị ảnh hưởng
  M03  fact_ket_qua_xn              chỉ định (của lượt khám hoặc đợt nội trú CÓ THẬT)
                                    → lấy mẫu → chạy máy → trả KQ; mốc chảy ngược lên M01
       fact_cdha                    chỉ định → thực hiện → trả KQ
       fact_pacs_storage            dung lượng PACS theo khung giờ trong ngày
  M04  fact_phau_thuat              mổ NGƯỜI ĐANG NẰM NỘI TRÚ → kết thúc, kèm vật tư
       fact_vat_tu_phau_thuat       dòng vật tư của ca mổ
  M06  fact_chi_dinh_dich_vu        CHI PHÍ của mọi dịch vụ đã thực hiện (billed)
       fact_thu_ngan                phiếu thu sinh TỪ chỉ định: ngoại trú thu ngay,
                                    nội trú tạm ứng lúc vào + quyết toán lúc ra viện
       fact_ra_soat_ho_so_bhyt      hồ sơ của ĐÚNG đợt vừa ra viện → gửi → có kết quả
  M07  fact_ton_kho_snapshot        trừ tồn ĐÚNG vật tư/thuốc vừa được dùng
  M10  fact_su_co_y_khoa            sự cố / near-miss (rất thưa) + tai biến mổ của M04

──────────────────────────────────────────────────────────────────────────────
DẤU VẾT ĐỂ DỌN — và chỗ KHÔNG dọn được
──────────────────────────────────────────────────────────────────────────────
Bảng có PK RIÊNG thì simulator dùng dải khoá riêng, `--cleanup` xoá đúng dải đó,
không đụng bộ seed:

    fact_kham_chua_benh        so_kham_benh_id LIKE 'SIM-%'
    fact_chi_dinh_dich_vu      id_chi_dinh   LIKE 'CDSIM%'
    fact_dieu_tri              luot_dieu_tri_id   >= 10_000_000_000
    fact_giuong_thay_doi       thay_doi_giuong_id >= 10_000_000_000
    fact_ket_qua_xn            id_kq_xn           >= 10_000_000_000
    fact_cdha                  id_cdha            >= 10_000_000_000
    fact_phau_thuat            ca_phau_thuat_id LIKE 'PTSIM%'
    fact_vat_tu_phau_thuat     ca_phau_thuat_id LIKE 'PTSIM%'
    fact_thu_ngan              id_thu_ngan   LIKE 'TNSIM%'
    fact_ra_soat_ho_so_bhyt    ma_ho_so      LIKE 'RSSIM%'
    fact_su_co_y_khoa          id_su_co      LIKE 'SCSIM%'

BA BẢNG SNAPSHOT thì KHÔNG: `fact_giuong_hang_ngay_snapshot`,
`fact_pacs_storage`, `fact_ton_kho_snapshot` có PK là (đối tượng × thời điểm),
nên simulator buộc phải GHI ĐÈ chính dòng của bộ seed — đó mới là hành vi đúng
(một giường trong một ngày chỉ có MỘT dòng; sinh khoá mới là đếm đúp giường).
Hệ quả: không có gì để xoá riêng, muốn về nguyên trạng thì `make seed-reset`.
"""

import argparse
import calendar
import csv
import json
import os
import random
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from seed_build import (  # noqa: E402  (cùng thư mục tools/, chỉ dùng stdlib)
    ANCHOR,
    ICD_CHI_NU,
    ICD_SAN_KHOA,
    PP_THEO_DICH_VU,
    PT_THEO_KHOA,
    VO_CAM_THEO_DICH_VU,
    VT_CHUNG,
    VT_DAC_THU,
    VT_THEO_PP,
    khoa_kham_hop_le,
    khoa_noi_tru_hop_le,
    la_san_phu,
)

SEED_DIR = Path(__file__).resolve().parents[1] / "seed"

# ── Cấu hình (env, có mặc định hợp lý) ────────────────────────────────────────
API_BASE = os.environ.get("SIM_API_BASE", "http://localhost:8000").rstrip("/")
INTERVAL = float(os.environ.get("SIM_INTERVAL_SECONDS", "30"))
API_KEY = os.environ.get("INGEST_API_KEY")  # nếu server bật INGEST_API_KEY

# Schema silver để ĐỌC trạng thái giường đang có người (xem `_nap_trang_thai_dang_mo`).
# Mặc định trùng `HDOS_SILVER_SCHEMA` của app. KHÔNG để default `iceberg.hdos_silver`:
# catalog `iceberg` đã gỡ cùng iceberg-rest, trỏ vào đó là luôn hỏng ngầm.
SIM_SILVER_SCHEMA = os.environ.get(
    "SIM_SILVER_SCHEMA", os.environ.get("HDOS_SILVER_SCHEMA", "hdos_silver.hdos_silver"))

# Module nào được chạy. Bỏ bớt để nhắm một màn hình, vd SIM_MODULES=m03.
MODULES = [m.strip() for m in os.environ.get(
    "SIM_MODULES", "m01,m02,m03,m04,m06,m07,m10").split(",") if m.strip()]

# Trọng số bốc module mỗi tick — M01 nặng nhất vì phòng khám là nơi đông nhất,
# M07 nhẹ vì kho chỉ nhúc nhích vài lần một ngày.
#
# M10 CỐ Ý RẤT NHẸ (2): sự cố y khoa là chuyện HIẾM. Để nó ngang M02 thì một ngày
# demo có vài chục sự cố — con số nói rằng bệnh viện này đang mất kiểm soát, và
# nó bơm thẳng vào mọi biểu đồ an toàn người bệnh của M10.
#
# M06 nặng hơn hoạt động lâm sàng (20) vì một lượt khám đẻ ra nhiều phiếu thu
# (khám + xét nghiệm + thuốc), nên số phiếu bao giờ cũng nhiều hơn số lượt.
WEIGHTS = {"m01": 40, "m02": 15, "m03": 25, "m04": 12, "m06": 20, "m07": 8, "m10": 2}

# ⚠️ MÀN "Ca cấp cứu chưa phân công" CẦN CẢ HAI CỜ CÙNG BẬT trên một lượt, nên nó
# sống bằng TÍCH của hai xác suất này, không phải riêng `UNASSIGNED_PROB`. Với bộ số
# cũ (0.08 × 0.15 = 1,2%) màn đó gần như luôn "No data" — trông y như hỏng, dù dữ
# liệu vẫn đúng. Nâng lên 0.22 × 0.45 ≈ 10% để lúc nào cũng có vài ca hiện ra.
#
# Và cửa sổ sống của một ca như thế RẤT HẸP: `_m01_step` đẩy Đang chờ → Đang khám là
# gán bác sĩ ngay (`is_phan_cong_KCB = True`), nên ca chưa phân công biến mất khỏi
# màn ngay bước sau. Vì vậy tăng xác suất là cách duy nhất giữ cho hàng đợi luôn có
# người — giảm lại thì màn đó rỗng trở lại, không phải lỗi code.
EMERGENCY_PROB = float(os.environ.get("SIM_EMERGENCY_PROB", "0.22"))
NEW_VISIT_PROB = float(os.environ.get("SIM_NEW_VISIT_PROB", "0.6"))    # M01: mở mới vs đẩy tiếp
UNASSIGNED_PROB = float(os.environ.get("SIM_UNASSIGNED_PROB", "0.45"))  # lượt chưa phân công BS
# Riêng ca CẤP CỨU: xác suất chưa phân công CAO HƠN HẲN, và hai cờ CÓ TƯƠNG QUAN
# chứ không rút độc lập nữa.
#
# Vì sao phải tương quan: trần hàng đợi (`MAX_VISITS`) chỉ cho ~15 lượt đăng ký mới
# mỗi burst 150 tick. Rút độc lập thì kỳ vọng ca vừa-cấp-cứu-vừa-chưa-phân-công là
# 15 × 0.22 × 0.45 ≈ 1.5 — đo thật ngày 03/08/2026 ra ĐÚNG 0, và màn "Ca cấp cứu
# chưa phân công" vẫn "No data" y như trước dù đã nâng cả hai xác suất.
#
# Và nó cũng đúng nghiệp vụ hơn: bệnh nhân cấp cứu vừa vào thì chưa kịp xếp bác sĩ —
# đó chính là những ca màn hình điều phối trực cần nhìn thấy.
EMERGENCY_UNASSIGNED_PROB = float(os.environ.get("SIM_EMERGENCY_UNASSIGNED_PROB", "0.7"))
MAX_BACKDATE_MIN = int(os.environ.get("SIM_MAX_BACKDATE_MIN", "20"))   # lùi giờ ĐK để có chờ thật
# Tỷ lệ lượt khám ĐƯỢC CHỈ ĐỊNH CẬN LÂM SÀNG. Đây là con số nuôi sống hai ô "Chờ
# CLS" và "Nhận KQ" của care_status — để 0 thì hai ô đó rỗng, đúng như bản cũ.
CLS_PROB = float(os.environ.get("SIM_CLS_PROB", "0.55"))
# Trong số lượt có CLS, bao nhiêu phần được chụp chiếu KÈM xét nghiệm. Để thấp:
# một lần CT/MRI là 1,2–2,2 triệu, gấp mười lần một xét nghiệm, nên chỉ cần 30% lượt
# có CLS đi chụp là riêng tiền chẩn đoán hình ảnh đã chiếm gần một phần ba trần ngày.
CDHA_KEM_PROB = float(os.environ.get("SIM_CDHA_KEM_PROB", "0.15"))
# Tỷ lệ lượt khám có kê đơn thuốc mang về.
THUOC_NGOAI_TRU_PROB = float(os.environ.get("SIM_THUOC_NGOAI_TRU_PROB", "0.6"))
# Tỷ lệ lượt khám xong được CHỈ ĐỊNH NHẬP VIỆN — nguồn duy nhất của M02.
NHAP_VIEN_CAP_CUU_PROB = float(os.environ.get("SIM_NHAP_VIEN_CC_PROB", "0.55"))
NHAP_VIEN_PROB = float(os.environ.get("SIM_NHAP_VIEN_PROB", "0.15"))
# Số giờ nằm tối thiểu trước khi được ra viện, và tỷ lệ ca điều trị ban ngày được
# ra sớm — xem `_du_dieu_kien_ra_vien`, đây là van giữ doanh thu nội trú đúng dáng.
LOS_MIN_GIO = float(os.environ.get("SIM_LOS_MIN_GIO", "20"))
SHORT_STAY_PROB = float(os.environ.get("SIM_SHORT_STAY_PROB", "0.12"))
ADMIT_PROB = float(os.environ.get("SIM_ADMIT_PROB", "0.45"))           # M02: nhập viện vs đẩy tiếp
ORDER_CLS_PROB = float(os.environ.get("SIM_ORDER_CLS_PROB", "0.5"))    # M03: chỉ định mới vs đẩy tiếp
OR_START_PROB = float(os.environ.get("SIM_OR_START_PROB", "0.45"))     # M04: vào mổ vs kết thúc

# TRẦN HÀNG ĐỢI — back-pressure, không phải trang trí. Xác suất "mở mới" luôn cao
# hơn "đẩy tiếp" (hàng đợi mới trông có việc), nên chạy dài thì số việc dang dở
# phình vô hạn: sau vài nghìn tick có 700 lượt chờ khám và "chờ TB" leo lên hàng
# nghìn phút. Chạm trần thì tick chỉ còn được phép ĐẨY TIẾP — hàng đợi dao động
# quanh trần thay vì trôi một chiều.
# ⚠️ TRẦN NÀY PHẢI NHỎ SO VỚI 50 BỆNH NHÂN CỦA DANH MỤC, và đó là điều bản trước
# không phải lo. Nay `_o_dau` khoá một người một chỗ, nên 45 lượt chờ khám sẽ CHIẾM
# GẦN TRỌN danh mục và không còn ai để nhập viện, để mổ, để có hồ sơ BHYT — M02/M04/
# M06 đói người trong khi phòng khám thì đầy. 18 để hàng đợi khám vẫn dày mà vẫn còn
# hơn nửa danh mục luân chuyển qua nội trú.
MAX_VISITS = int(os.environ.get("SIM_MAX_QUEUE_KCB", "18"))
MAX_XN = int(os.environ.get("SIM_MAX_QUEUE_XN", "20"))
MAX_CDHA = int(os.environ.get("SIM_MAX_QUEUE_CDHA", "12"))
MAX_OR = int(os.environ.get("SIM_MAX_QUEUE_OR", "5"))
# Giữ lại tối thiểu 20% giường trống: kín 100% thì mọi lượt nhập viện sau đều
# rơi vào nhánh "hết giường" và M02 đứng hình.
BED_HEADROOM = float(os.environ.get("SIM_BED_HEADROOM", "0.2"))

ABNORMAL_PROB = float(os.environ.get("SIM_XN_ABNORMAL_PROB", "0.18"))  # KQ ngoài khoảng ref
CRITICAL_PROB = float(os.environ.get("SIM_XN_CRITICAL_PROB", "0.04"))  # KQ vượt ngưỡng nguy kịch
TAI_BIEN_PROB = float(os.environ.get("SIM_TAI_BIEN_PROB", "0.06"))
TU_VONG_PROB = float(os.environ.get("SIM_TU_VONG_PROB", "0.01"))

# ── Dải khoá riêng của simulator ─────────────────────────────────────────────
# Cao hơn hẳn mọi khoá của bộ seed (lớn nhất: 5_500_150) nên không bao giờ đè
# nhầm, và `--cleanup` xoá được bằng một điều kiện `>=` duy nhất.
#
# CÓ THÊM "Ô CỦA LẦN CHẠY" (`_RUN_BLOCK`), không chỉ base cố định. Bản đầu chỉ có
# base: bộ đếm khởi động lại từ 1 mỗi lần gọi, nên lần chạy thứ hai sinh lại đúng
# 9_100_001, 9_100_002… và ingest upsert theo PK ⇒ GHI ĐÈ lần trước. Chạy
# `--burst 300` mười lần vẫn chỉ có chừng ấy dòng, trong khi tưởng là dồn thêm.
# Mỗi lần chạy nay chiếm một ô 10.000 khoá riêng, đánh số theo (ngày trong năm ×
# phút trong ngày) nên hai lần chạy khác phút — hoặc khác ngày — không bao giờ
# đụng nhau.
ID_BASE = {
    "dieu_tri": 10_000_000_000,
    "giuong_thay_doi": 20_000_000_000,
    "kq_xn": 30_000_000_000,
    "cdha": 40_000_000_000,
}
ID_MIN = min(ID_BASE.values())      # ngưỡng `--cleanup`: mọi khoá sim đều >= mốc này


# ── Đọc danh mục từ seed/*.csv ───────────────────────────────────────────────
def _rows(name: str) -> list[dict]:
    """Đọc `seed/<name>.csv`. Ô trống = None (cùng quy ước với seed_reset)."""
    with (SEED_DIR / f"{name}.csv").open(encoding="utf-8") as f:
        return [{k: (v if v != "" else None) for k, v in r.items()}
                for r in csv.DictReader(f)]


def _f(v) -> float | None:
    return None if v is None else float(v)


def _i(v) -> int | None:
    return None if v is None else int(v)


# `seed_reset` tịnh tiến mọi mốc sao cho ANCHOR = hôm nay. Simulator phải dịch y
# hệt khi đọc lại khoá ngày trong CSV, nếu không sẽ ghi snapshot vào ngày mà bộ
# seed đã dịch đi mất — dòng mới nằm lạc, dòng cũ vẫn nguyên.
REAL_TODAY = date.today()
SHIFT_DAYS = (REAL_TODAY - ANCHOR).days


def _shift_key(k: int) -> int:
    d = datetime.strptime(str(k), "%Y%m%d").date() + timedelta(days=SHIFT_DAYS)
    return int(d.strftime("%Y%m%d"))


# Giữ NGUYÊN cả dòng hồ sơ (`ho_so`), không chỉ mã và tên: khoa khám, khoa nội
# trú, dịch vụ mổ và mã bệnh đều SUY TỪ tuổi + giới của chính bệnh nhân đó — cùng
# một luật với bộ seed (`seed_build.khoa_kham_hop_le` …). Bốc khoa ngẫu nhiên như
# bản trước thì dữ liệu bơm thêm lại dựng ra "bé 4 tuổi nằm Nội tổng hợp" và "mổ
# lấy thai cho bệnh nhân nam" ngay trên nền seed đã sạch.
PATIENTS = [{"ma": r["ma_benh_nhan"], "ten": r["ten_benh_nhan"], "ho_so": r}
            for r in _rows("dim_benh_nhan")]
_HO_SO_BN = {p["ma"]: p["ho_so"] for p in PATIENTS}
DEPTS = _rows("dim_phong_ban")
DEPT_ALL = [d["ma_phong_ban"] for d in DEPTS]
# Khoa khám của ca THƯỜNG không còn khai ở đây: nó suy từ tuổi/giới bệnh nhân qua
# `khoa_kham_hop_le` (xem PATIENTS ở trên). Danh sách phẳng cũ rải người lớn vào
# khoa Nhi và ngược lại.
# Khoa CẤP CỨU riêng: ca cấp cứu phải tiếp nhận ở đây, không rải sang phòng khám.
DEPT_CAP_CUU = [d["ma_phong_ban"] for d in DEPTS
                if d["loai_phong_ban"] == "Cấp cứu"] or DEPT_ALL

_NV = _rows("dim_nhan_vien")
BS_DIEU_TRI = [r["ma_nhan_vien"] for r in _NV if r["vai_tro"] == "BS điều trị"]
# Bác sĩ điều trị TRA THEO KHOA: lượt khám của khoa Nhi phải do bác sĩ khoa Nhi
# khám. Bốc trong cả danh sách thì phần lớn lượt lệch khoa — đúng lỗi bộ seed cũ
# (320/387 lượt) mà bộ seed đã sửa; simulator bơm thêm thì cũng phải theo.
BS_THEO_KHOA: dict[str, list[str]] = {}
for _r in _NV:
    if _r["vai_tro"] == "BS điều trị":
        BS_THEO_KHOA.setdefault(_r["ma_khoa"], []).append(_r["ma_nhan_vien"])


def _bs_cua_khoa(khoa: str) -> str:
    return random.choice(BS_THEO_KHOA.get(khoa) or BS_DIEU_TRI)
BS_DOC = [r["ma_nhan_vien"] for r in _NV if r["vai_tro"] == "BS đọc"]
BS_PT = [r["ma_nhan_vien"] for r in _NV if r["vai_tro"] == "BS phẫu thuật"]
BS_GM = [r["ma_nhan_vien"] for r in _NV if r["vai_tro"] == "BS gây mê"]
DIEU_DUONG = [r["ma_nhan_vien"] for r in _NV if r["vai_tro"] == "Điều dưỡng"]
KTV = [r["ma_nhan_vien"] for r in _NV if r["vai_tro"] == "KTV"]

XN_LIST = _rows("dim_xet_nghiem")
CRITICAL = {r["ma_xn"]: r for r in _rows("dim_nguong_critical")}
CDHA_LIST = _rows("dim_dich_vu_cdha")
PHONG_MO = [r["ma_phong_mo"] for r in _rows("dim_phong_mo")]
DV_PT = _rows("dim_dich_vu")
VAT_TU = _rows("dim_vat_tu")

# Giường: dim_giuong_benh KHÔNG có cột khoa — khoa của giường chỉ tồn tại trên
# fact snapshot. Đọc từ đó, đồng thời nhặt luôn `snapshot_key` của (giường × ngày)
# để lát nữa GHI ĐÈ đúng dòng thay vì sinh khoá mới (xem docstring đầu file).
_SNAP = _rows("fact_giuong_hang_ngay_snapshot")
BED_DEPT = {r["ma_giuong_benh_key"]: r["ma_phong_ban"] for r in _SNAP}
# Tra theo (khoá ngày, giường) chứ không chỉ theo giường: `--backfill` ghi vào
# ngày khác hôm nay, và vòng lặp dài cũng có lúc chạy qua nửa đêm.
SNAP_KEY = {(_shift_key(int(r["ngay_key"])), r["ma_giuong_benh_key"]): int(r["snapshot_key"])
            for r in _SNAP}

# TOÀN BỘ giường có trong danh mục. Giường nào đang có người thì nằm trong
# `_beds_busy`, và `_beds_busy` được NẠP TỪ DỮ LIỆU THẬT lúc khởi động — xem
# `_nap_trang_thai_dang_mo()`.
BEDS_ALL = sorted(BED_DEPT)

# Giường đang có người theo BỘ SEED. Chỉ còn là ĐƯỜNG LÙI khi không đọc được dữ
# liệu thật (chưa cài gói `trino` / không tới được Trino). Đọc `trang_thai` của
# lượt điều trị chứ không đọc sự kiện giường nên chỉ đúng với bộ seed nguyên bản.
_BEDS_SEED_BUSY = {r["ma_giuong_benh"] for r in _rows("fact_dieu_tri")
                   if str(r["trang_thai"]).lower() in ("1", "true")}

# Tồn kho gom theo NGÀY CHỐT (đã dịch). Bộ seed chốt 3 ngày; simulator trừ dần
# lát cắt của ngày nó đang mô phỏng.
TON_THEO_NGAY: dict[int, list[dict]] = {}
for _r in _rows("fact_ton_kho_snapshot"):
    TON_THEO_NGAY.setdefault(_shift_key(int(_r["ngay_key"])), []).append(_r)

# ── Danh mục M06 (tài chính) ─────────────────────────────────────────────────
DV_VIEN_PHI = _rows("dim_dich_vu_vien_phi")
DON_GIA = {r["ma_dich_vu"]: float(r["don_gia_chuan"] or 0) for r in DV_VIEN_PHI}

# ⚠️ KHÔNG CÓ BẢNG TRỌNG SỐ BỐC DỊCH VỤ Ở ĐÂY NỮA — cố ý, và đây là chỗ quan trọng
# nhất của bản tái cấu trúc.
#
# Bản cũ bốc dịch vụ ngẫu nhiên từ `dim_dich_vu_vien_phi` rồi phải nắn lại bằng một
# bảng trọng số tay (Khám 30 · Thuốc 25 · CLS 25 · VT 12 · Giường 7 · PTTT 1), vì
# bốc đều thì một ca THAY VAN TIM 42 triệu ra thường ngang một viên Paracetamol
# 1.200đ (đo trên .60 ngày 03/08/2026: 33 phiếu cộng ra 168,9 triệu = 984% kế hoạch
# ngày). Trọng số chữa được con số, nhưng KHÔNG chữa được cái sai gốc: phiếu thu
# nói về những dịch vụ mà KHÔNG AI TỪNG THỰC HIỆN. Doanh thu theo khoa không khớp
# lượng việc theo khoa, và không dòng thu nào truy ngược được tới một lượt khám,
# một phiếu XN hay một ca mổ.
#
# Nay phiếu thu sinh TỪ `fact_chi_dinh_dich_vu`, mà chỉ định lại sinh TỪ việc đã
# làm thật (khám xong → DV_KHAM; trả KQ XN → DV_XN_*; mổ xong → DV_PT* + vật tư;
# ra viện → ngày giường + thuốc). Tần suất vì thế TỰ ĐÚNG theo luồng bệnh viện —
# đúng cách `seed_build.py` làm, và là lý do bộ seed không cần bảng trọng số nào.
#
# Bảng tra dưới đây nối mã của từng module sang mã viện phí. Mã phải TRÙNG KHÍT,
# nếu không thì "chỉ định" và "thu tiền" nói về hai bộ dịch vụ khác nhau và không
# đối chiếu được dòng nào — chính là bẫy mà `gen_tai_chinh` cảnh báo.
DV_KHAM_THUONG, DV_KHAM_CAP_CUU = "DV_KHAM01", "DV_KHAM02"
# XN `XN_CBC` → `DV_XN_CBC`; CĐHA `CT_SO_NAO` → `DV_CT_SO_NAO`. Ca mổ và vật tư
# dùng THẲNG mã của mình (`DV_PT01`, `VT0401`) vì danh mục viện phí dựng từ chúng.
DV_GIUONG = {"Thường": "DV_GB_TH", "Dịch vụ": "DV_GB_DV", "Hồi sức": "DV_GB_HS"}
LOAI_GIUONG = {r["ma_giuong_benh"]: r["loai_giuong"] for r in _rows("dim_giuong_benh")}
DV_THUOC = sorted(ma for ma, r in
                  {r["ma_dich_vu"]: r for r in DV_VIEN_PHI}.items()
                  if r["loai_dich_vu"] == "Thuốc")


def _dv_cua(ma_dv: str | None) -> str | None:
    """Mã viện phí có thật, hoặc None. Chỉ định mã không có trong danh mục là dựng
    ra một dòng tiền không tra được đơn giá — thà bỏ dòng đó còn hơn."""
    return ma_dv if ma_dv in DON_GIA else None


DOI_TUONG = _rows("dim_doi_tuong_thanh_toan")
# Thu ngân là NGƯỜI LẬP PHIẾU. Rơi về BS điều trị nếu bộ seed chưa có vai trò này —
# thà gán một nhân viên có thật còn hơn để NULL rồi màn hình hiện "—" ở cột người thu.
THU_NGAN = [r["ma_nhan_vien"] for r in _NV if r["vai_tro"] == "Kế toán viện phí"] or BS_DIEU_TRI
GIAM_DINH = [r["ma_nhan_vien"] for r in _NV if r["vai_tro"] == "Giám định BHYT"] or THU_NGAN
# Đối tượng CÓ BHYT — quyết định phiếu có phần `bhyt_tra` hay bệnh nhân trả hết.
# ⚠️ CHỈ QUỸ BHYT, KHÔNG PHẢI MỌI ĐỐI TƯỢNG "Có BH" (sửa 03/08/2026).
# Nhóm "Có BH" của dim gồm CẢ "BH tư nhân". Lọc theo nhóm như bản cũ thì bệnh nhân
# bảo hiểm tư nhân cũng sinh hồ sơ ráp BHYT (`fact_ra_soat_ho_so_bhyt`) — sai
# nghiệp vụ: hồ sơ đó là hồ sơ thanh toán với cơ quan BHXH, bảo hiểm tư nhân không
# đi qua đường này. Cùng gốc lẫn lộn với `bhyt_tra` chứa tiền BH tư nhân.
DOI_TUONG_BHYT = {int(r["doi_tuong_key"]) for r in DOI_TUONG
                  if (r.get("ten_doi_tuong") or "").strip() == "BHYT"}

# ⚠️ ĐỐI TƯỢNG THANH TOÁN GẮN CỐ ĐỊNH THEO BỆNH NHÂN, đọc từ dữ liệu seed đã có.
#
# Bản cũ bốc `random.choice(DOI_TUONG)` cho TỪNG PHIẾU, nên cùng một người lúc thì
# BHYT lúc thì viện phí — ngay trong một đợt điều trị. Đó là dữ liệu tự mâu thuẫn:
# biểu đồ cơ cấu doanh thu không bao giờ khớp số thẻ BHYT của `dim_benh_nhan`, và
# một đợt nội trú có thể vừa sinh hồ sơ BHYT vừa có phiếu thu 100% tự trả.
#
# Đọc từ `fact_chi_dinh_dich_vu` của bộ seed thay vì bốc lại: người đã có mặt trong
# kho thì giữ nguyên đối tượng cũ, nên phiếu simulator sinh thêm cho họ vẫn cùng
# một cơ cấu chi trả với phần seed. Người chưa có thì gán ổn định theo mã (hash của
# chính mã bệnh nhân), không phải theo thứ tự bốc.
DOI_TUONG_CUA_BN = {r["ma_benh_nhan"]: int(r["doi_tuong_key"])
                    for r in _rows("fact_chi_dinh_dich_vu") if r["doi_tuong_key"]}
_DT_KEYS = sorted(int(r["doi_tuong_key"]) for r in DOI_TUONG) or [1]


def _doi_tuong(bn: str) -> int:
    dt = DOI_TUONG_CUA_BN.get(bn)
    if dt is None:
        dt = _DT_KEYS[sum(bytearray(bn.encode())) % len(_DT_KEYS)]
        DOI_TUONG_CUA_BN[bn] = dt
    return dt


# Cơ cấu chi trả (phần bảo hiểm trả, phần bệnh nhân CÙNG CHI TRẢ) — lấy TỪ CHÍNH
# bộ sinh seed, không gõ lại: hai bản sao của cùng một tỷ lệ thì sớm muộn lệch nhau
# và lúc đó phiếu của simulator chia tiền khác phiếu của seed trong cùng một bảng.
try:
    from seed_build import CO_CAU_CHI_TRA, TAM_UNG_MUC  # noqa: E402
except ImportError:                                     # bộ sinh đổi tên hằng số
    # Bộ ba: (quỹ BHYT trả, BẢO HIỂM TƯ NHÂN trả, bệnh nhân cùng chi trả).
    # Phải khớp `seed_build.CO_CAU_CHI_TRA` — lệch thì phiếu của simulator chia tiền
    # khác phiếu của seed trong cùng một bảng.
    CO_CAU_CHI_TRA = {1: (0.80, 0.0, 0.15), 2: (0.0, 0.0, 0.0),
                      3: (0.0, 0.0, 0.0), 4: (0.0, 0.70, 0.0)}
    TAM_UNG_MUC = [3000000, 5000000, 8000000, 12000000]


def _tach_tien(tong: float, dt: int) -> tuple[float, float, float, float, float]:
    """Chia một khoản thu thành (bhyt_tra, bh_tu_tra, bn_tra, bncct, bntt).

    `bntt` tính bằng PHÉP TRỪ chứ không nhân tỷ lệ cuối — mấy lần làm tròn độc lập
    thì bất biến `thanh_tien = bhyt_tra + bh_tu_tra + bncct + bntt` vỡ ở đúng những
    dòng không ai để ý. Copy đúng cách `seed_build._tach_tien` làm.

    QUỸ BHYT ≠ BẢO HIỂM TƯ NHÂN (tách 03/08/2026) — xem chú thích ở
    `seed_build.CO_CAU_CHI_TRA`.
    """
    r_bh, r_bh_tu, r_cct = CO_CAU_CHI_TRA.get(dt, (0.0, 0.0, 0.0))
    bhyt = round(tong * r_bh)
    bh_tu = round(tong * r_bh_tu)
    bncct = round(tong * r_cct)
    bntt = tong - bhyt - bh_tu - bncct
    return float(bhyt), float(bh_tu), float(bncct + bntt), float(bncct), float(bntt)

# ── TRẦN DOANH THU NGÀY ──────────────────────────────────────────────────────
# Back-pressure cho M06, cùng lý do với TRẦN HÀNG ĐỢI ở trên nhưng cho TIỀN.
#
# Trọng số dịch vụ mới chỉ chữa được ĐƠN GIÁ MỘT PHIẾU; nó không chữa được việc
# doanh thu cộng dồn MỘT CHIỀU. Phiếu thu là sự kiện một lần, không có hàng đợi
# nào để tự ghìm như lượt khám hay ca mổ, nên chạy càng lâu số càng phình: vòng
# lặp 30s chạy hết một buổi (~960 tick) vẫn cộng ra ~54 triệu = 315% kế hoạch
# ngày. Card "Doanh thu" lại đỏ vô nghĩa, chỉ là bằng một đường khác.
#
# Chạm trần thì CẢ module M06 nghỉ tới hết ngày — xem `_tick_m06()`.
#
# Trần lấy từ CHÍNH kế hoạch của bộ seed chứ không phải một số chọn tay, để card
# "% kế hoạch" và trần không bao giờ lệch nhau khi bộ seed đổi kế hoạch.
#
# ⚠️ THÁNG NEO, KHÔNG PHẢI THÁNG HIỆN TẠI. `seed_reset` dịch `thang_key` theo SỐ
# THÁNG (xem `MONTH_KEY_COLS` ở đó), nên tháng của bộ seed rơi vào hôm nay sau khi
# dịch chính là THÁNG CỦA `ANCHOR`. Đọc thẳng tháng hiện tại từ CSV chưa dịch là
# đọc nhầm sang kế hoạch của một tháng khác.
#
# Chấp nhận một sai số nhỏ: giả định của cả file là `seed_reset` chạy HÔM NAY
# (xem `SHIFT_DAYS`). Reset cách đây vài ngày mà đã sang tháng mới thì trần vẫn
# tính theo kế hoạch tháng neo, còn màn hình chia cho kế hoạch tháng sau — lệch
# đúng bằng chênh lệch kế hoạch hai tháng (506 tr → 532 tr, ~5%), tức card hiện
# ~95% thay vì ~100% kế hoạch. Không đáng đánh đổi thêm một lớp suy luận tháng.
KE_HOACH_THANG_NEO = sum(
    float(r["ke_hoach_doanh_thu"] or 0) for r in _rows("fact_ke_hoach_doanh_thu")
    if str(r["thang_key"]) == f"{ANCHOR:%Y%m}")

# Đặt env này (đơn vị VND) để ép trần khác, vd demo muốn thấy vượt kế hoạch.
# `SIM_REVENUE_DAILY_CAP=0` = BỎ TRẦN.
_CAP_ENV = os.environ.get("SIM_REVENUE_DAILY_CAP")

# Doanh thu simulator đã sinh cho ngày đang mô phỏng. THEO TIẾN TRÌNH, tự reset
# khi sang ngày mới (và khi `--backfill` chuyển sang ngày khác, vì khoá theo
# `_now().date()`). Khởi động lại là nạp lại hạn mức — chấp nhận có chủ ý: muốn
# biết hôm nay đã thu bao nhiêu thì phải hỏi Trino, mà `--burst` và vòng lặp
# thường KHÔNG cần gói `trino` (xem hướng dẫn đầu file).
_DT_DA_SINH: dict = {"ngay": None, "tong": 0.0}


def _tran_doanh_thu(d: date) -> float:
    """Trần doanh thu của ngày `d`. 0 = không chặn."""
    if _CAP_ENV is not None:
        return float(_CAP_ENV)
    # Chia cho số ngày của ĐÚNG tháng `d`, không phải 30: tháng 2 và tháng 31
    # ngày ra hai mức trần khác nhau, đúng như cách M06 suy kế hoạch ngày.
    return KE_HOACH_THANG_NEO / calendar.monthrange(d.year, d.month)[1]


def _so_du_doanh_thu(d: date) -> dict:
    """Bộ đếm doanh thu của ngày `d`, tự reset khi sang ngày mới."""
    if _DT_DA_SINH["ngay"] != d:
        _DT_DA_SINH.update(ngay=d, tong=0.0)
    return _DT_DA_SINH


# Hồ sơ BHYT chỉ tồn tại cho người CÓ BẢO HIỂM — người khám dịch vụ không có hồ sơ
# nào để rà soát. Nay không phải lọc bằng danh sách này nữa mà lọc bằng ĐỐI TƯỢNG
# THẬT CỦA BỆNH NHÂN VỪA RA VIỆN (xem `_m02_discharge`), nên hồ sơ không những đúng
# loại đối tượng mà còn đúng người.
ICD_LIST = [r["ma_benh_ICD10"] for r in _rows("dim_ma_benh_icd10")]


def _icd_cua(bn: str) -> str:
    """Mã bệnh chính hợp với GIỚI và TUỔI bệnh nhân.

    Bốc thẳng trong danh mục thì hồ sơ BHYT có "bệnh nhân nam — đẻ một thai bằng
    mổ lấy thai"; bộ seed đã chặn ở `_icd_hop_le`, simulator chặn ở đây.
    """
    ho_so = _HO_SO_BN[bn]
    ds = [m for m in ICD_LIST if m not in ICD_CHI_NU or ho_so["gioi_tinh"] == "Nữ"]
    ds = [m for m in ds if m not in ICD_SAN_KHOA or la_san_phu(ho_so)]
    return random.choice(ds or ICD_LIST)

# Lỗi RPA rà ra, kèm ĐỀ XUẤT XỬ LÝ đi cùng. Ghép cặp cứng chứ không bốc riêng hai
# cột: một cảnh báo "sai mức hưởng BHYT" mà đề xuất "xoá dòng trùng" thì kế toán
# đọc xong không biết phải làm gì, và đó đúng là thứ khiến bảng cảnh báo bị bỏ qua.
LOI_RPA = [
    ("Chỉ định cận lâm sàng vượt định mức của phác đồ, thiếu chỉ định của bác sĩ điều trị",
     "Bổ sung y lệnh và biện giải trong bệnh án, hoặc loại khỏi đề nghị thanh toán"),
    ("Sai mức hưởng BHYT so với thẻ (áp 100% cho thẻ mức 80%)",
     "Áp lại mức hưởng theo thẻ, tính lại phần cùng chi trả"),
    ("Dịch vụ kỹ thuật trùng trong cùng một ngày điều trị",
     "Xoá dòng trùng, giữ một lần chỉ định"),
    ("Ngày giường đề nghị nhiều hơn số ngày điều trị thực tế trên hồ sơ",
     "Đối chiếu lại sự kiện giường, cắt phần chênh khỏi đề nghị"),
    ("Mã ICD chính không tương thích với dịch vụ kỹ thuật đã chỉ định",
     "Rà lại chẩn đoán ra viện, sửa mã ICD trước khi xuất XML"),
    ("Thuốc ngoài danh mục BHYT chi trả vẫn nằm trong phần đề nghị thanh toán",
     "Chuyển sang phần bệnh nhân tự trả, xuất lại bảng kê"),
]
# Kết quả rà soát KHÁC 'OK' — chuỗi này chính là điều kiện lọc của card "Sai lệch
# RPA phát hiện" và bảng cảnh báo (`kq_ra_soat <> 'OK'`). Giữ đúng chữ của bộ seed.
KQ_CAN_SUA = "Cần sửa"
# (Tỷ lệ hồ sơ có lỗi và tỷ lệ bị BHXH từ chối khai ở khối M06, cạnh nơi dùng.)
# `SIM_RPA_TICK_PROB` của bản cũ đã BỎ: nhịp M06 không còn chia đôi giữa "lập phiếu
# thu" và "rà soát" nữa — số hồ sơ nay bằng đúng số đợt nội trú BHYT đã ra viện.

# ── Danh mục M10 (chất lượng & ATNB) ─────────────────────────────────────────
LOAI_SU_CO = [r["ma_loai_su_co"] for r in _rows("dim_loai_su_co")]
# Mức độ nặng hiếm dần: near-miss nhiều nhất, NC3 gần như không có. Rải đều 4 mức
# sẽ cho ra một bệnh viện có 25% sự cố gây tổn thương nặng — con số vô lý và nó
# bơm thẳng vào biểu đồ phân loại của M10.
TRONG_SO_SU_CO = {"NC0": 55, "NC1": 30, "NC2": 12, "NC3": 3}
# Sự cố MỚI ghi nhận thì đang điều tra; các trạng thái sau là kết quả của quá
# trình xử lý, không phải thứ có ngay lúc báo cáo.
RCA_MOI = "RCA_DTRA"
MO_TA_SU_CO = [
    "Nhầm liều thuốc khi chuẩn bị — điều dưỡng phát hiện lúc đối chiếu y lệnh",
    "Người bệnh trượt ngã tại hành lang khoa, không chấn thương",
    "Suýt truyền nhầm nhóm máu — phát hiện khi kiểm tra chéo trước truyền",
    "Chậm trả kết quả xét nghiệm cấp cứu quá thời gian quy định",
    "Sai sót ghi chép hồ sơ bệnh án, phát hiện khi bình bệnh án",
    "Thiết bị theo dõi báo động giả nhiều lần trong ca trực",
    "Người bệnh phản ứng nhẹ sau tiêm, đã xử trí ổn định",
]

# Phương pháp mổ / vô cảm KHÔNG khai lại ở đây nữa mà lấy từ `seed_build`
# (`PP_THEO_DICH_VU`, `VO_CAM_THEO_DICH_VU`). Hai danh sách riêng dùng chữ khác
# nhau cho cùng một thứ — "Mổ nội soi" ở đây vs "Nội soi" trong seed, "Gây mê NKQ"
# vs "Gây mê nội khí quản" — nên biểu đồ gom nhóm theo phương pháp tách một
# phương pháp thành hai cột, tuỳ dòng đó do simulator hay do seed sinh ra.

# ══════════════════════════════════════════════════════════════════════════════
# SỔ TRUNG TÂM — nơi giữ cho các module KHÔNG nói ngược nhau
# ══════════════════════════════════════════════════════════════════════════════
# ĐÂY LÀ THỨ BẢN CŨ KHÔNG CÓ, và là nguyên nhân gốc của mọi mâu thuẫn trên màn hình.
#
# Bản cũ có 7 hàm tick ĐỘC LẬP, mỗi hàm tự `random.choice(PATIENTS)`. Danh mục chỉ
# 50 bệnh nhân trong khi trần hàng đợi cộng lại là 45 lượt chờ khám + tối đa 40
# giường + 20 phiếu XN + 12 ca CĐHA + 5 ca mổ — nhiều "chỗ" hơn số người. Hệ quả
# KHÔNG THỂ TRÁNH: cùng một bệnh nhân vừa nằm hai giường, vừa đang mổ, vừa xếp hàng
# ở phòng khám. Không câu SQL nào sai; dữ liệu sai từ lúc sinh.
#
# `_o_dau` là khoá "MỘT NGƯỜI MỘT CHỖ": ai đang trong viện thì có mặt ở đây, và
# `_patient()` chỉ bốc người KHÔNG có trong sổ.
_o_dau: dict[str, str] = {}   # ma_bn -> "ngoai_tru" | "noi_tru" | "phong_mo"

# ── Trạng thái trong bộ nhớ ───────────────────────────────────────────────────
_seq: dict[str, int] = {}
_visits: list[dict] = []      # M01 — {"row":…, "cls":bool, "xn":…} lượt khám chưa xong
_cho_nhap_vien: list[dict] = []  # M01→M02 — lượt khám đã chốt nhập viện, chờ có giường
_stays: list[dict] = []       # M02 — {"dt":…, "ev":…} lượt nội trú chưa ra viện
_beds_busy: set[str] = set()  # M02 — giường simulator đang chiếm
_xn: list[dict] = []          # M03 — phiếu XN chưa trả kết quả
_cdha: list[dict] = []        # M03 — ca CĐHA chưa trả kết quả
_ors: list[dict] = []         # M04 — {"rows": [...]} ca mổ đang mổ
_rooms_busy: set[str] = set()  # M04 — phòng mổ simulator đang dùng
_ton: dict[int, dict] = {}    # M07 — {khoá ngày: {(kho, mã, lô): dòng tồn}}
_kho_cho_xuat: list[tuple] = []  # M04/M01→M07 — (mã hàng, số lượng) đã dùng, chờ trừ tồn
_ho_so: list[dict] = []       # M06 — hồ sơ BHYT chưa có kết quả cuối từ BHXH
_pacs_gb = 0.0                # M03 — dung lượng PACS đã dùng, tăng dần
_SNAP_OK = True               # cho phép ghi đè ảnh chụp giường (xem `_kiem_ngay_neo`)

# Chỉ định của từng lượt nội trú — nguồn để QUYẾT TOÁN lúc ra viện và để cộng
# `tong_chi` của hồ sơ BHYT. Giữ trong bộ nhớ vì cả hai việc đó xảy ra ở cuối đợt,
# và hỏi lại Trino cho từng lượt là một vòng mạng cho mỗi lần ra viện.
_chi_dinh_cua_luot: dict[int, list[dict]] = {}
_so_phieu_cua: dict[tuple, str] = {}   # (bệnh nhân, ngày) -> số phiếu thu dùng chung


# ── ĐỒNG HỒ ────────────────────────────────────────────────────────────────────
# Mọi mốc thời gian đi qua `_now()`, KHÔNG gọi thẳng `datetime.now()`. Nhờ vậy
# `--backfill` chỉ cần dời một biến là cả bộ sinh chuyển sang ngày khác — không
# phải viết bản sao logic thứ hai cho "dữ liệu quá khứ", vốn là chỗ hai đường
# sinh lệch nhau lúc nào không biết.
_CLOCK: datetime | None = None      # None = đồng hồ thật

# ⚠️ GIỜ VIỆT NAM, KHÔNG PHẢI GIỜ MÁY (sửa 03/08/2026).
#
# `datetime.now()` trả giờ local của máy chạy. Máy `.60` chạy UTC, trong khi serving
# hỏi Trino với session `Asia/Ho_Chi_Minh` (`app/shared/trino_client.py`) — nên mọi
# mốc simulator ghi ra bị lùi 7 tiếng so với `current_timestamp` mà các câu SQL dùng
# để trừ. Hậu quả đo được ngày 03/08/2026 trên .60: ca vừa tạo 22 phút trước hiện
# "chờ 441 phút", đúng bằng 22 + 420. Cùng lỗi đó thổi phồng chờ khám TB, TAT, LOS —
# mọi con số tính bằng `date_diff(..., current_timestamp)`.
#
# Cột `time_*` là timestamp KHÔNG mang timezone, nên phải cắt tzinfo sau khi đổi:
# để nguyên offset thì `_iso()` sinh ra chuỗi có "+07:00" và ingest hỏng.
try:
    from zoneinfo import ZoneInfo
    _TZ_VN = ZoneInfo("Asia/Ho_Chi_Minh")
except Exception:                   # thiếu tzdata → dùng offset cố định, VN không có DST
    _TZ_VN = timezone(timedelta(hours=7))


def _now() -> datetime:
    if _CLOCK is not None:
        return _CLOCK
    return datetime.now(_TZ_VN).replace(tzinfo=None)


def _today() -> date:
    return _now().date()


_NOW0 = datetime.now()
# Ô khoá của LẦN CHẠY này: (ngày trong năm × 1440 + phút trong ngày) × 10.000.
# Trần 366×1440×10.000 = 5,27 tỷ — vẫn nằm gọn dưới bước 10 tỷ giữa hai base, nên
# ô của bảng này không bao giờ tràn sang dải của bảng kia.
_RUN_BLOCK = (int(_NOW0.strftime("%j")) * 1440 + _NOW0.hour * 60 + _NOW0.minute) * 10_000


def _id(table: str) -> int:
    """Khoá kế tiếp của `table` — duy nhất cả trong lần chạy lẫn giữa các lần."""
    return ID_BASE[table] + _RUN_BLOCK + _n(table)


def _n(key: str) -> int:
    _seq[key] = _seq.get(key, 0) + 1
    return _seq[key]


def _iso(minutes_ago: int = 0) -> str:
    return (_now() - timedelta(minutes=minutes_ago)).strftime("%Y-%m-%dT%H:%M:%S")


def _iso_chuan(v) -> str | None:
    """Chuẩn hoá mốc thời gian đọc từ Trino về ĐÚNG dạng `_iso()` sinh ra.

    Trino trả timestamp dạng '2026-07-30 01:42:26.000000' (dấu CÁCH, có micro-giây).
    Cột `time_*` ở ingest chỉ khai là `str` nên chuỗi đó lọt qua và được lưu y
    nguyên — trộn hai định dạng trong cùng một cột. Điều đó làm vỡ `Source.ts()`
    của app: khi nguồn ở chế độ varchar nó gọi `from_iso8601_timestamp`, và hàm này
    ĐÒI chữ 'T' — gặp dấu cách là ném lỗi cả câu truy vấn.
    """
    if v is None or v == "":
        return None
    return datetime.fromisoformat(str(v)).strftime("%Y-%m-%dT%H:%M:%S")


def _day_key(dt: datetime | None = None) -> int:
    return int((dt or _now()).strftime("%Y%m%d"))


def _mins(a: str, b: str) -> int:
    return int((datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds() // 60)


def _post(table: str, rows: list[dict]) -> bool:
    body = json.dumps({"rows": rows, "source": "simulator"}).encode()
    headers = {"Content-Type": "application/json"}
    if API_KEY:
        headers["X-API-Key"] = API_KEY
    req = urllib.request.Request(
        f"{API_BASE}/api/v1/ingest/{table}", data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            r.read()
            return True
    except urllib.error.HTTPError as e:
        print(f"  [!] {table} HTTP {e.code}: {e.read()[:300]}")
    except Exception as e:  # noqa: BLE001 — công cụ demo, log rồi bỏ qua tick này
        print(f"  [!] {table} lỗi: {e}")
    return False


def _patient() -> dict | None:
    """Một bệnh nhân ĐANG KHÔNG Ở ĐÂU TRONG VIỆN, hoặc None nếu hết người rảnh.

    Trả None chứ KHÔNG rơi về `random.choice(PATIENTS)`: rơi về là quay lại đúng
    lỗi cũ (một người ở hai chỗ), chỉ khác là lỗi xuất hiện muộn hơn và khó thấy
    hơn. Hết người rảnh nghĩa là viện đã kín theo đúng danh mục 50 bệnh nhân — nơi
    gọi phải bỏ nhịp đó, và các nhịp "đẩy tiếp" vẫn chạy nên hàng đợi tự giải phóng.
    """
    ranh = [p for p in PATIENTS if p["ma"] not in _o_dau]
    return random.choice(ranh) if ranh else None


def _giu(bn: str, o_dau: str) -> None:
    _o_dau[bn] = o_dau


def _nha(bn: str) -> None:
    _o_dau.pop(bn, None)


# ══════════════════════════════════════════════════════════════════════════════
# TIỀN — chỉ định dịch vụ (chi phí) và phiếu thu (doanh thu)
# ══════════════════════════════════════════════════════════════════════════════
def _chi_dinh(moc: datetime, bn: str, ma_dv: str | None, khoa: str, nv: str | None,
              luot: int | None, sl: float = 1.0, da_thu: bool = False) -> dict | None:
    """Ghi MỘT dòng `fact_chi_dinh_dich_vu` cho một dịch vụ ĐÃ THỰC HIỆN THẬT.

    Đây là bản lề của cả bản tái cấu trúc: mọi đồng tiền trong hệ thống đều bắt đầu
    từ đây, và dòng nào ở đây cũng ứng với một việc có thật ở M01/M02/M03/M04.

    `thanh_tien` Ở BẢNG NÀY LÀ CHI PHÍ PHÁT SINH (billed), KHÔNG PHẢI DOANH THU —
    doanh thu chỉ có một nguồn là `fact_thu_ngan.la_doanh_thu = true`. Chênh lệch
    giữa hai bảng mới là thứ đáng nhìn, và đúng là cái "chỉ định vs thanh toán lệch
    1,2%" mà card RPA của M06 nói tới.

    `luot` NULL = ngoại trú (thu ngay tại quầy); có `luot` = chi phí của đợt nội
    trú, được giữ lại để QUYẾT TOÁN một lượt lúc ra viện.
    """
    ma_dv = _dv_cua(ma_dv)
    if ma_dv is None:
        return None
    gia = DON_GIA[ma_dv]
    row = {
        "id_chi_dinh": f"CDSIM{moc:%Y%m%d}-{_n('chi_dinh'):05d}",
        "date_key": _day_key(moc),
        # dim_time chốt theo GIỜ (24 dòng HH00) — phút phải quy về 0, không thì join
        # sang dim_time hụt và biểu đồ theo giờ mất cột, im lặng.
        "time_key": moc.hour * 100,
        "ma_benh_nhan": bn, "ma_dich_vu": ma_dv, "ma_phong_ban": khoa,
        "ma_nhan_vien": nv,
        "doi_tuong_key": _doi_tuong(bn),
        "luot_dieu_tri_id": luot,
        "so_luong": float(sl), "don_gia": float(gia),
        "thanh_tien": float(round(gia * sl)),
        "trang_thai": "Đã thu" if da_thu else "Chưa thu",
    }
    if not _post("fact_chi_dinh_dich_vu", [row]):
        return None
    if luot is not None:
        _chi_dinh_cua_luot.setdefault(luot, []).append(row)
    return row


def _so_phieu(bn: str, d: date) -> str:
    """Một bệnh nhân · một ngày · MỘT số phiếu, nhiều dòng dịch vụ dùng chung.

    Đúng hình dạng phiếu thu thật, và là thứ làm cột `so_phieu` có nghĩa: mỗi dòng
    một số phiếu thì cột đó chỉ là khoá thứ hai chứ không phải một tờ phiếu.
    """
    key = (bn, d)
    if key not in _so_phieu_cua:
        _so_phieu_cua[key] = f"PTSIM-{d:%Y%m%d}-{len(_so_phieu_cua) + 1:05d}"
    return _so_phieu_cua[key]


def _gui_thu(rows: list[dict]) -> None:
    """POST một mẻ dòng thu và cộng phần DOANH THU vào bộ đếm của ngày.

    Gộp mẻ chứ không gửi từng dòng: một phiếu thu quyết toán nội trú có thể có vài
    chục dòng dịch vụ, và mỗi dòng một request là vài chục vòng mạng cho một tờ
    phiếu. Ingest vốn nhận `rows` là mảng — đây đúng là hình dạng nó chờ.
    """
    if not rows or not _post("fact_thu_ngan", rows):
        return
    for r in rows:
        if r["la_doanh_thu"]:
            _so_du_doanh_thu(datetime.strptime(str(r["date_key"]), "%Y%m%d").date())[
                "tong"] += float(r["thanh_tien"])


def _thu(moc: datetime, bn: str, ma_dv: str | None, khoa: str, luot: int | None,
         tong: float, loai: str, vao: str | None = None, ra: str | None = None,
         gui: bool = True) -> dict:
    """Ghi MỘT dòng phiếu thu. BA BẤT BIẾN TIỀN, sai một cái là mọi biểu đồ M06 lệch:

        thanh_tien = bhyt_tra + bn_tra
        bn_tra     = bncct + bntt
        la_doanh_thu chỉ TRUE với loại phiếu "Thu tiền"

    Tạm ứng · Hoàn ứng · Miễn giảm là tiền bệnh nhân đưa vào / lấy ra, KHÔNG phải
    tiền dịch vụ — ghi nhận doanh thu cho chúng là đếm hai lần cùng một đồng. Chúng
    cũng KHÔNG đi qua cơ cấu chi trả BHYT (bệnh nhân nộp trọn), nên `_tach_tien`
    chỉ áp cho phiếu "Thu tiền".

    `time_key` là GIỜ TRÒN (HH00) — cùng lý do với `_chi_dinh`.
    """
    dt = _doi_tuong(bn)
    if loai == "Thu tiền":
        bhyt, bh_tu, bn_tra, bncct, bntt = _tach_tien(tong, dt)
    else:
        bhyt, bh_tu, bn_tra, bncct, bntt = 0.0, 0.0, float(tong), 0.0, float(tong)
    la_dt = loai == "Thu tiền"
    row = {
        # Tiền tố TNSIM để `--cleanup` xoá đúng dòng của simulator.
        "id_thu_ngan": f"TNSIM{moc:%Y%m%d%H%M%S}-{_n('thu_ngan'):04d}",
        "date_key": _day_key(moc), "time_key": moc.hour * 100,
        "ma_benh_nhan": bn, "ma_dich_vu": ma_dv, "ma_phong_ban": khoa,
        "ma_nhan_vien": random.choice(THU_NGAN),
        "doi_tuong_key": dt, "luot_dieu_tri_id": luot,
        "time_vao_vien": vao, "time_ra_vien": ra,
        "so_phieu": _so_phieu(bn, moc.date()), "loai_phieu": loai,
        "thanh_tien": float(tong), "bhyt_tra": bhyt, "bh_tu_tra": bh_tu,
        "bn_tra": bn_tra, "bncct": bncct, "bntt": bntt,
        "la_doanh_thu": la_dt,
    }
    if gui:
        _gui_thu([row])
    return row


# ══════════════════════════════════════════════════════════════════════════════
# M01 — Khám chữa bệnh
# ══════════════════════════════════════════════════════════════════════════════
# ── SÁU TRẠNG THÁI CỦA MỘT LƯỢT KHÁM — và vì sao phải đủ cả sáu ───────────────
#
# `dashboard/care_status` và `m01/patient_flow_steps` chia lượt khám thành 6 ô. Bản
# cũ chỉ đi qua 3 ô: `time_chi_dinh_cls`, `trang_thai_xn_id`, `time_lay_mau`,
# `time_chay_may_xn`, `time_tra_ket_qua_xn` được khởi tạo NULL và KHÔNG hàm nào ghi
# lại, nên hai ô "Chờ CLS" và "Nhận KQ" vĩnh viễn bằng 0 — trông y như SQL hỏng. Và
# bước cuối gán một lúc cả y lệnh lẫn thanh toán nên ô "Kê đơn" sống chưa tới 1 nhịp.
#
#   1. Chờ khám    kham=1
#   2. Đang khám   kham=2, time_chi_dinh_cls NULL          ← khám lâm sàng lần 1
#   3. Chờ CLS     kham=2, xn=1, time_chi_dinh_cls có      ← đã bắn phiếu XN thật
#   4. Nhận KQ     xn=4 (Đã trả KQ), time_ra_ylenh NULL
#   5. Kê đơn      ylenh='Đã xuất thuốc', time_hoan_thanh NULL
#   6. Hoàn thành  kham=3, tt=3
#
# Trạng thái XN của lượt KHÔNG tự bịa: nó do chính phiếu XN của lượt đó đẩy lên
# (xem `_xn_cap_nhat_luot`). Lượt không được chỉ định CLS thì giữ xn=6 "Đã đăng ký
# khám (Không có XN)" suốt đời — đúng cột nghĩa của dim, và nó không lọt vào ô 3/4.
XN_TT_CHUA_CO = 6      # dim_trang_thai_xn: Đã đăng ký khám (Không có XN)
XN_TT_CHO = 1          # Chờ xét nghiệm
XN_TT_LAY_MAU = 2      # Đã lấy mẫu
XN_TT_DANG_CHAY = 3    # Đang xét nghiệm
XN_TT_TRA_KQ = 4       # Đã trả kết quả


def _m01_new() -> None:
    """Lượt khám MỚI ở trạng thái Đang chờ (đã lùi giờ ĐK để có số phút chờ thật)."""
    p = _patient()
    if p is None:
        return          # hết bệnh nhân rảnh — xem `_patient()`
    # Quyết CẤP CỨU TRƯỚC: xác suất chưa phân công phụ thuộc vào nó (xem
    # `EMERGENCY_UNASSIGNED_PROB`). Đảo thứ tự hai dòng này là hai cờ trở lại độc
    # lập và màn "Ca cấp cứu chưa phân công" rỗng như cũ.
    cap_cuu = random.random() < EMERGENCY_PROB
    assigned = random.random() > (EMERGENCY_UNASSIGNED_PROB if cap_cuu else UNASSIGNED_PROB)
    v = {k: None for k in (
        "ma_tt_thanh_toan", "trang_thai_ylenh_thuoc",
        "time_bat_dau_kham", "time_chi_dinh_cls", "time_lay_mau", "time_chay_may_xn",
        "time_tra_ket_qua_xn", "time_ra_ylenh", "time_thanh_toan", "time_xuat_thuoc",
        "time_hoan_thanh")}
    # Ca cấp cứu vào thẳng khoa Cấp cứu, không rải sang phòng khám thường: khoa
    # trên lượt là nơi TIẾP NHẬN, và một "ca cấp cứu" ghi ở khoa Ung bướu thì
    # màn điều phối trực đọc ra một hàng đợi không có thật.
    # Ca thường thì khoa SUY TỪ TUỔI/GIỚI: trẻ dưới 16 vào Nhi, người lớn vào Khám
    # bệnh / Tim mạch, sản phụ có thêm khoa Sản.
    khoa = random.choice(DEPT_CAP_CUU) if cap_cuu else random.choice(khoa_kham_hop_le(p["ho_so"]))
    v.update({
        "so_kham_benh_id": f"SIM-{_now():%Y%m%d%H%M%S}-{_n('kcb')}",
        "benh_nhan_ma": p["ma"],
        "benh_nhan_ten": p["ten"],
        "ma_nhan_vien": _bs_cua_khoa(khoa) if assigned else None,
        "ma_phong_ban": khoa,
        "trang_thai_kham_id": 1,
        "trang_thai_xn_id": XN_TT_CHUA_CO,
        "is_ca_cap_cuu": cap_cuu,
        "is_phan_cong_KCB": assigned,
        "trang_thai_nhap_vien": False,   # mới đăng ký, chưa khám xong → chưa quyết
        "time_dang_ky_kham": _iso(random.randint(1, MAX_BACKDATE_MIN)),
    })
    if _post("fact_kham_chua_benh", [v]):
        _giu(p["ma"], "ngoai_tru")
        _visits.append({"row": v, "cls": None, "cd": []})
        cc = " · CẤP CỨU" if v["is_ca_cap_cuu"] else ""
        pc = "" if assigned else " · CHƯA phân công BS"
        print(f"  → [M01] đăng ký {v['so_kham_benh_id']} · {p['ten']} · {v['ma_phong_ban']}{cc}{pc}")


def _m01_push(w: dict, label: str) -> None:
    if _post("fact_kham_chua_benh", [w["row"]]):
        print(f"  ↻ [M01] {w['row']['so_kham_benh_id']} · {w['row']['benh_nhan_ten']} → {label}")


def _m01_step() -> None:
    """Đẩy 1 lượt tiến ĐÚNG 1 bước trong 6 trạng thái ở trên."""
    w = random.choice(_visits)
    v = w["row"]

    # 1 → 2: vào bàn khám.
    if v["trang_thai_kham_id"] == 1:
        v["trang_thai_kham_id"] = 2
        v["time_bat_dau_kham"] = _iso()
        # Vào tới bàn khám thì chắc chắn đã có bác sĩ — chốt nốt ca chưa phân công.
        if not v["ma_nhan_vien"]:
            v["ma_nhan_vien"] = random.choice(BS_DIEU_TRI)
            v["is_phan_cong_KCB"] = True
        _m01_push(w, "Đang khám")
        return

    # 2 → 3: bác sĩ quyết có chỉ định cận lâm sàng hay không.
    if w["cls"] is None:
        if random.random() < CLS_PROB:
            w["cls"] = True
            v["time_chi_dinh_cls"] = _iso()
            v["trang_thai_xn_id"] = XN_TT_CHO
            _m01_push(w, "Chờ CLS")
            # PHIẾU XN THẬT của chính lượt này — cùng bệnh nhân, cùng khoa, cùng BS.
            _m03_order_xn(w)
            if random.random() < CDHA_KEM_PROB:
                _m03_order_cdha(w)
        else:
            w["cls"] = False
            _m01_push(w, "khám lâm sàng, không chỉ định CLS")
        return

    # Đang chờ kết quả CLS: KHÔNG cho lượt vượt lên trước kết quả của chính nó.
    # Đẩy hộ phiếu XN một bước thay vì bỏ nhịp — nếu không thì bật riêng SIM_MODULES=m01
    # là mọi lượt kẹt vĩnh viễn ở ô "Chờ CLS" và hàng đợi chỉ có vào không có ra.
    if w["cls"] and v["trang_thai_xn_id"] != XN_TT_TRA_KQ:
        grp = next((g for g in _xn if g.get("visit") is w), None)
        if grp is not None:
            _m03_step_xn(grp)
            return
        # KHÔNG CÓ PHIẾU NÀO ĐỂ ĐẨY (POST chỉ định hỏng, hoặc phiếu đã rời hàng đợi
        # mà lượt chưa kịp nhận mốc). Coi như kết quả đã về rồi đi tiếp — nếu return
        # ở đây thì `_don_dep_cuoi_ngay` chạy `while _visits` sẽ QUAY VÔ TẬN, mất cả
        # tiến trình vì một lỗi mạng, đúng loại bẫy mà `_m03_step_xn` đã dính một lần.
        v["trang_thai_xn_id"] = XN_TT_TRA_KQ
        v["time_tra_ket_qua_xn"] = _iso()
        _m01_push(w, "Nhận KQ (không tra được phiếu XN)")
        return

    # 4 → 5: ra y lệnh + xuất thuốc. TÁCH khỏi bước thanh toán, xem chú thích 6 ô.
    if not v["time_ra_ylenh"]:
        v["time_ra_ylenh"] = _iso()
        v["time_xuat_thuoc"] = _iso()
        v["trang_thai_ylenh_thuoc"] = "Đã xuất thuốc"
        _m01_push(w, "Kê đơn · đã xuất thuốc")
        # Đơn thuốc là CHI PHÍ CÓ THẬT và cũng là HÀNG XUẤT KHO có thật — ghi cả hai
        # vế ở đây thì "thuốc bán ra" của M06 đối chiếu được với "thuốc xuất kho"
        # của M07, đúng như hai module dùng chung một bộ mã đã hứa.
        # ĐƠN NGOẠI TRÚ NHỎ: 1 loại, 1–2 đơn vị, và không phải lượt nào cũng có
        # thuốc. Để 1–2 loại × 1–10 đơn vị như liều nội trú thì riêng tiền thuốc
        # ngoại trú đã 5,7 triệu/buổi — bằng một phần ba trần kế hoạch NGÀY, cho
        # một khoản đáng lẽ là phần nhỏ nhất của hoá đơn phòng khám.
        if random.random() < THUOC_NGOAI_TRU_PROB:
            ma_t = random.choice(DV_THUOC)
            sl = random.choice([1, 1, 2])
            cd = _chi_dinh(_now(), v["benh_nhan_ma"], ma_t, v["ma_phong_ban"],
                           v["ma_nhan_vien"], None, sl)
            if cd:
                w["cd"].append(cd)
                _kho_cho_xuat.append((ma_t, sl))
        return

    # 5 → 6: thanh toán, hoàn thành lượt.
    v["trang_thai_kham_id"] = 3
    v["time_thanh_toan"] = _iso()
    v["ma_tt_thanh_toan"] = 3
    v["time_hoan_thanh"] = _iso()
    # Khám xong mới chốt được có nhập viện hay không; ca cấp cứu vào nhiều hơn.
    # Tỷ lệ CAO HƠN bản trước (0.35/0.06) vì nay đây là NGUỒN DUY NHẤT của M02: để
    # nguyên thì cả một buổi chỉ có vài lượt nhập viện và 50 giường gần như trống.
    nhap_vien = random.random() < (NHAP_VIEN_CAP_CUU_PROB if v["is_ca_cap_cuu"]
                                   else NHAP_VIEN_PROB)
    v["trang_thai_nhap_vien"] = nhap_vien
    _visits.remove(w)
    _m01_push(w, "Đã khám xong" + (" · CHỈ ĐỊNH NHẬP VIỆN" if nhap_vien else ""))

    # Tiền khám — dịch vụ cuối cùng của lượt, ghi lúc chốt.
    cd = _chi_dinh(_now(), v["benh_nhan_ma"],
                   DV_KHAM_CAP_CUU if v["is_ca_cap_cuu"] else DV_KHAM_THUONG,
                   v["ma_phong_ban"], v["ma_nhan_vien"], None)
    if cd:
        w["cd"].append(cd)
    _thu_ngoai_tru(w)

    if nhap_vien:
        # GIỮ bệnh nhân lại trong sổ (`ngoai_tru`) cho tới khi M02 nhận: nhả ra là
        # M01 có thể mở lượt khám mới cho chính người đang chờ giường.
        _cho_nhap_vien.append(w)
    else:
        _nha(v["benh_nhan_ma"])


def _thu_ngoai_tru(w: dict) -> None:
    """Thu tiền TOÀN BỘ dịch vụ ngoại trú của lượt, trên MỘT số phiếu.

    Đây là chỗ "phiếu thu sinh từ chỉ định": mỗi dòng thu ứng đúng một dòng
    `fact_chi_dinh_dich_vu` đã ghi trước đó, cùng bệnh nhân · cùng khoa · cùng giá.
    Bản cũ bốc dịch vụ ngẫu nhiên từ danh mục nên không dòng thu nào truy được về
    một việc đã làm.

    Chỉ định được RE-POST với `trang_thai='Đã thu'` (upsert theo `id_chi_dinh`) —
    nếu không thì bảng chi phí mãi mãi "Chưa thu" trong khi tiền đã vào, và chênh
    lệch chỉ-định-vs-thanh-toán mà card RPA đọc sẽ luôn bằng 100%.
    """
    v = w["row"]
    now = _now()
    phieu = []
    for cd in w["cd"]:
        phieu.append(_thu(now, v["benh_nhan_ma"], cd["ma_dich_vu"], cd["ma_phong_ban"],
                          None, cd["thanh_tien"], "Thu tiền", gui=False))
        cd["trang_thai"] = "Đã thu"
    _gui_thu(phieu)
    if w["cd"]:
        _post("fact_chi_dinh_dich_vu", w["cd"])
        tong = sum(c["thanh_tien"] for c in w["cd"])
        print(f"  → [M06] thu ngoại trú {_so_phieu(v['benh_nhan_ma'], now.date())} · "
              f"{v['benh_nhan_ten']} · {len(w['cd'])} dòng · {tong:,.0f}đ")


def _tick_m01() -> None:
    # ⚠️ KHÔNG chặn nhận bệnh theo TRẦN DOANH THU ở đây — đã thử và sai.
    # Trần chạm sớm thì M01 ngừng mở lượt mới, hàng đợi rút cạn về 0 và cuối buổi
    # MỌI lượt đều ở trạng thái "Hoàn thành": năm ô đầu của care_status rỗng sạch,
    # đúng cái triệu chứng mà bản này sinh ra để chữa. Trần nay đặt ở chỗ doanh thu
    # THẬT SỰ được ghi nhận — lúc quyết toán ra viện (xem `_du_dieu_kien_ra_vien`).
    if len(_visits) >= MAX_VISITS:
        _m01_step()
        return
    (_m01_new if (not _visits or random.random() < NEW_VISIT_PROB) else _m01_step)()


# ══════════════════════════════════════════════════════════════════════════════
# M02 — Nội trú & giường bệnh
# ══════════════════════════════════════════════════════════════════════════════
def _snapshot(bed: str, dept: str, occupied: bool, patient: str | None,
              stay_id: int | None, hours: float) -> None:
    """Cập nhật ô (giường × HÔM NAY) — GHI ĐÈ dòng của bộ seed, không sinh khoá mới.

    Giường nào không có trong bộ seed hôm nay thì bỏ qua: tự đặt `snapshot_key`
    mới ở đây là tạo dòng thứ hai cho cùng một (giường, ngày), và mọi phép đếm
    giường sẽ nhân đôi mà không có lỗi nào báo.

    Bị TẮT khi bộ seed trên server neo ở ngày khác hôm nay (xem `_kiem_ngay_neo`):
    `snapshot_key` là PK MỘT CỘT, nên ghi `ngay_key = hôm nay` lên khoá của dòng
    hôm qua không phải là thêm dòng mới — nó KÉO dòng hôm qua sang hôm nay và xoá
    sổ ảnh chụp giường của ngày cũ.
    """
    if not _SNAP_OK:
        return
    key = SNAP_KEY.get((_day_key(), bed))
    if key is None:
        return
    _post("fact_giuong_hang_ngay_snapshot", [{
        "snapshot_key": key,
        "ngay_key": _day_key(),
        "ma_giuong_benh_key": bed,
        "ma_phong_ban": dept,
        "da_su_dung_flag": occupied,
        "ma_benh_nhan_key": patient,
        "luot_dieu_tri_id": stay_id,
        "so_gio_su_dung": round(hours, 2),
    }])


def _hours_today(t0_iso: str) -> float:
    """Số giờ giường bị chiếm TÍNH TRONG NGÀY HÔM NAY (cắt ở 00:00), tối đa 24."""
    t0 = datetime.fromisoformat(t0_iso)
    start = max(t0, datetime.combine(_today(), datetime.min.time()))
    return max(0.0, min(24.0, (_now() - start).total_seconds() / 3600))


def _m02_admit() -> None:
    """Nhận MỘT bệnh nhân TỪ HÀNG CHỜ NHẬP VIỆN của M01 — không bốc người ngoài đường.

    Đây là mối nối M01 → M02. Bản cũ để `_m02_admit` tự `random.choice(PATIENTS)`,
    trong khi M01 vẫn chốt `trang_thai_nhap_vien = True` cho 35% ca cấp cứu — hai
    con số ở hai màn hình nói về hai nhóm người hoàn toàn khác nhau, và không có
    bệnh nhân nào đi trọn được đường khám → nhập viện.

    Hàng chờ rỗng thì KHÔNG nhập viện ai cả. Đó là hành vi đúng: chưa ai được chỉ
    định nhập viện thì khoa nội trú không có bệnh nhân mới, và `_tick_m02` sẽ chuyển
    sang đẩy tiếp các đợt đang nằm.
    """
    if not _cho_nhap_vien:
        return
    free = [b for b in BEDS_ALL if b not in _beds_busy]
    if not free:
        print("  · [M02] hết giường trống, bệnh nhân nằm chờ tại khoa")
        return
    w = _cho_nhap_vien.pop(0)
    kb = w["row"]
    ho_so = _HO_SO_BN[kb["benh_nhan_ma"]]
    # Khoa nội trú phải NHẬN ĐƯỢC bệnh nhân này: trẻ dưới 16 chỉ nằm khoa Nhi, khoa
    # Sản chỉ nhận sản phụ. Trong số khoa hợp lệ thì ưu tiên khoa đã tiếp nhận ở
    # M01 (ca cấp cứu nằm lại giường khoa Cấp cứu). Không còn giường đúng chuyên
    # khoa thì để bệnh nhân NẰM CHỜ — xếp bừa sang khoa khác là dựng lại đúng cảnh
    # "bé 4 tuổi nằm Nội tổng hợp" mà bộ seed vừa dọn.
    hop_le = set(khoa_noi_tru_hop_le(ho_so, cap_cuu=kb["is_ca_cap_cuu"] is True))
    dung_khoa = [b for b in free if BED_DEPT[b] in hop_le]
    if not dung_khoa:
        # Đẩy xuống CUỐI hàng, không trả về đầu: trả về đầu thì một bệnh nhi chờ
        # giường Nhi chặn luôn mọi người phía sau, và khoa nội trú đứng im.
        print(f"  · [M02] hết giường đúng chuyên khoa cho {kb['benh_nhan_ten']}, nằm chờ")
        _cho_nhap_vien.append(w)
        return
    cung_khoa = [b for b in dung_khoa if BED_DEPT[b] == kb["ma_phong_ban"]]
    bed = random.choice(cung_khoa or dung_khoa)
    dept = BED_DEPT[bed]
    p = {"ma": kb["benh_nhan_ma"], "ten": kb["benh_nhan_ten"]}
    # Nhập viện NGAY SAU khi khám xong, không lùi giờ ngẫu nhiên: mốc vào viện phải
    # đứng sau `time_hoan_thanh` của lượt khám đã chỉ định nhập viện, nếu không thì
    # bệnh nhân "vào viện trước khi được khám".
    t0 = _iso()
    stay_id = _id("dieu_tri")
    dt = {
        "luot_dieu_tri_id": stay_id,
        "ma_benh_nhan": p["ma"],
        "ma_phong_ban": dept,
        "ma_bac_si_dt": _bs_cua_khoa(dept),
        "ma_giuong_benh": bed,
        "time_nhap_vien_dt": t0,
        "trang_thai": 1,                 # 1 = đang điều trị
        "time_ra_vien": None,
        "so_ngay_dt": round(_mins(t0, _iso()) / 1440, 2),
        "is_nguy_kich": random.random() < 0.12,
    }
    ev = {
        "thay_doi_giuong_id": _id("giuong_thay_doi"),
        "luot_dieu_tri_id": stay_id,
        "ma_benh_nhan": p["ma"],
        "loai_su_kien_giuong_id": 1,     # Gán giường
        "ma_phong_ban": dept,
        "ma_giuong_benh": bed,
        "time_bat_dau_nam": t0,
        "time_ket_thuc_nam": None,
        "so_ngay_dt": None,
        # Truy được ngược về lượt khám đã chỉ định nhập viện — `fact_dieu_tri` không
        # có cột trỏ sang M01, nên `reason` là chỗ duy nhất giữ được mối nối đó.
        "reason": f"Nhập viện từ lượt khám {kb['so_kham_benh_id']}",
    }
    if _post("fact_dieu_tri", [dt]) and _post("fact_giuong_thay_doi", [ev]):
        _beds_busy.add(bed)
        _giu(p["ma"], "noi_tru")
        _stays.append({"dt": dt, "ev": ev, "ten": p["ten"], "kb": kb["so_kham_benh_id"]})
        _chi_dinh_cua_luot.setdefault(stay_id, [])
        _snapshot(bed, dept, True, p["ma"], stay_id, _hours_today(t0))
        nk = " · NGUY KỊCH" if dt["is_nguy_kich"] else ""
        print(f"  → [M02] nhập viện #{stay_id} · {p['ten']} · {dept} · giường {bed}{nk}")
        # TẠM ỨNG ngay lúc vào viện — tiền GIỮ HỘ, `la_doanh_thu = false`. Viện phí
        # nội trú chỉ ghi nhận doanh thu tại thời điểm QUYẾT TOÁN ra viện, nên đợt
        # còn nằm chỉ có tạm ứng. Bỏ bước này thì mọi đợt nội trú của simulator
        # không có đồng nào cho tới lúc ra viện và ô "Tạm ứng" của M06 luôn rỗng.
        _thu(_now(), p["ma"], None, dept, stay_id,
             float(random.choice(TAM_UNG_MUC)), "Tạm ứng", t0, None)


def _close_event(s: dict, loai: int, reason: str) -> None:
    """Đóng đợt chiếm giường: điền giờ kết thúc, rồi ghi RIÊNG một sự kiện đóng.

    ⚠️ KHÔNG SỬA `loai_su_kien_giuong_id`/`reason` CỦA DÒNG ĐANG CÓ. Bản trước ghi
    đè chính dòng đó, nên sự kiện "Gán giường" BIẾN MẤT khỏi kho ngay khi bệnh nhân
    ra viện — nó bị viết lại thành "Giải phóng giường". Hai hậu quả đo được:
      · số lượt gán giường trong ngày TỤT dần mỗi khi có người ra viện;
      · mất luôn `reason` "Nhập viện từ lượt khám SIM-…", tức đứt mối truy vết
        M01 → M02 mà bộ kiểm liên thông canh.

    Bộ seed làm đúng: giữ dòng loại 1 (điền `time_ket_thuc_nam` khi đợt kết thúc) và
    THÊM một dòng loại 2/3 cho sự kiện đổi/giải phóng. Nay theo đúng mô hình đó.
    """
    ev = s["ev"]
    end = _iso()
    ev["time_ket_thuc_nam"] = end
    ev["so_ngay_dt"] = round(_mins(ev["time_bat_dau_nam"], end) / 1440, 2)
    _post("fact_giuong_thay_doi", [ev])
    _post("fact_giuong_thay_doi", [{
        "thay_doi_giuong_id": _id("giuong_thay_doi"),
        "luot_dieu_tri_id": ev["luot_dieu_tri_id"],
        "ma_benh_nhan": ev["ma_benh_nhan"],
        "loai_su_kien_giuong_id": loai,
        "ma_phong_ban": ev["ma_phong_ban"],
        "ma_giuong_benh": ev["ma_giuong_benh"],
        "time_bat_dau_nam": end,
        "time_ket_thuc_nam": end,
        "so_ngay_dt": 0.0,
        "reason": reason,
    }])


def _m02_transfer(s: dict) -> None:
    # Đổi giường được, nhưng KHÔNG được đổi sang khoa mà bệnh nhân không thuộc về.
    # Đây là cửa hậu của luật chuyên khoa: `_m02_admit` xếp đúng khoa rồi, nhưng
    # nhịp đổi giường bốc trong TOÀN BỘ giường trống nên vài tick sau bé 9 tuổi đã
    # nằm khoa Sản — và vì `ma_phong_ban` của đợt bị ghi đè theo giường mới, cả
    # khoa lẫn bác sĩ điều trị đều lệch theo.
    hop_le = set(khoa_noi_tru_hop_le(_HO_SO_BN[s["dt"]["ma_benh_nhan"]], cap_cuu=True))
    free = [b for b in BEDS_ALL if b not in _beds_busy and BED_DEPT[b] in hop_le]
    if not free:
        return
    old = s["dt"]["ma_giuong_benh"]
    new = random.choice(free)
    _close_event(s, 2, "Đổi giường theo yêu cầu chuyên môn")
    _snapshot(old, BED_DEPT[old], False, None, None, _hours_today(s["ev"]["time_bat_dau_nam"]))
    _beds_busy.discard(old)

    t0 = _iso()
    s["ev"] = {
        "thay_doi_giuong_id": _id("giuong_thay_doi"),
        "luot_dieu_tri_id": s["dt"]["luot_dieu_tri_id"],
        "ma_benh_nhan": s["dt"]["ma_benh_nhan"],
        "loai_su_kien_giuong_id": 2,     # Đổi giường
        "ma_phong_ban": BED_DEPT[new],
        "ma_giuong_benh": new,
        "time_bat_dau_nam": t0,
        "time_ket_thuc_nam": None,
        "so_ngay_dt": None,
        "reason": "Chuyển từ giường " + old,
    }
    s["dt"]["ma_giuong_benh"] = new
    # Chuyển sang khoa khác thì BÁC SĨ ĐIỀU TRỊ cũng đổi theo — người bàn giao là
    # bác sĩ của khoa mới. Giữ nguyên bác sĩ cũ là đợt điều trị do bác sĩ khoa khác
    # phụ trách, đúng lỗi bộ seed vừa dọn.
    if BED_DEPT[new] != s["dt"]["ma_phong_ban"]:
        s["dt"]["ma_bac_si_dt"] = _bs_cua_khoa(BED_DEPT[new])
    s["dt"]["ma_phong_ban"] = BED_DEPT[new]
    if _post("fact_giuong_thay_doi", [s["ev"]]) and _post("fact_dieu_tri", [s["dt"]]):
        _beds_busy.add(new)
        _snapshot(new, BED_DEPT[new], True, s["dt"]["ma_benh_nhan"],
                  s["dt"]["luot_dieu_tri_id"], _hours_today(t0))
        print(f"  ↻ [M02] #{s['dt']['luot_dieu_tri_id']} · {s['ten']} đổi giường {old} → {new}")


def _m02_discharge(s: dict) -> None:
    dt = s["dt"]
    bed = dt["ma_giuong_benh"]
    luot = dt["luot_dieu_tri_id"]
    dt["trang_thai"] = 0                 # 0 = xuất viện
    dt["time_ra_vien"] = _iso()
    dt["so_ngay_dt"] = round(_mins(dt["time_nhap_vien_dt"], dt["time_ra_vien"]) / 1440, 2)
    dt["is_nguy_kich"] = False           # chỉ ca CÒN NẰM mới có thể nguy kịch
    _close_event(s, 3, "Ra viện")
    if not _post("fact_dieu_tri", [dt]):
        return
    _beds_busy.discard(bed)
    _stays.remove(s)
    _snapshot(bed, BED_DEPT[bed], False, None, None,
              _hours_today(s["ev"]["time_bat_dau_nam"]))
    print(f"  ↻ [M02] #{luot} · {s['ten']} ra viện, trả giường {bed}")

    # ── Chi phí của đợt: ngày giường + thuốc nội trú ──────────────────────────
    # Ghi lúc ra viện chứ không rải từng ngày: simulator mô phỏng theo NHỊP, một đợt
    # thường gói gọn trong ngày, và rải từng ngày sẽ đẻ ra ngày giường của tương lai.
    # Số ngày lấy từ chính `so_ngay_dt` đã tính, tối thiểu 1 — bệnh viện tính tròn
    # ngày giường, nằm 3 tiếng vẫn là một ngày giường.
    so_ngay = max(1, round(dt["so_ngay_dt"] or 0))
    ma_gb = DV_GIUONG.get(LOAI_GIUONG.get(bed, "Thường"), "DV_GB_TH")
    _chi_dinh(_now(), dt["ma_benh_nhan"], ma_gb, dt["ma_phong_ban"],
              dt["ma_bac_si_dt"], luot, so_ngay)
    for ma_t in random.sample(DV_THUOC, min(len(DV_THUOC), random.randint(1, 3))):
        sl = random.choice([1, 2, 4, 10])
        if _chi_dinh(_now(), dt["ma_benh_nhan"], ma_t, dt["ma_phong_ban"],
                     dt["ma_bac_si_dt"], luot, sl):
            _kho_cho_xuat.append((ma_t, sl))

    _quyet_toan(s)
    _nha(dt["ma_benh_nhan"])


def _quyet_toan(s: dict) -> None:
    """QUYẾT TOÁN đợt nội trú: mỗi dòng chi phí của đợt thành một dòng thu.

    Đây là chỗ doanh thu nội trú được ghi nhận, và ghi nhận MỘT LẦN tại thời điểm
    ra viện — đúng nghiệp vụ viện phí, và đúng cách bộ seed làm (`gen_tai_chinh`:
    "đợt còn nằm chỉ có tạm ứng, không có doanh thu").

    Toàn bộ chi phí của đợt đã nằm sẵn trong `_chi_dinh_cua_luot`: ngày giường và
    thuốc vừa ghi ở trên, cộng với XN/CĐHA đã chỉ định trong lúc nằm và ca mổ nếu
    có. Không dòng nào bịa thêm ở đây.
    """
    dt = s["dt"]
    luot = dt["luot_dieu_tri_id"]
    bn, vao, ra = dt["ma_benh_nhan"], dt["time_nhap_vien_dt"], dt["time_ra_vien"]
    rows = _chi_dinh_cua_luot.pop(luot, [])
    now = _now()
    phieu = []
    for cd in rows:
        phieu.append(_thu(now, bn, cd["ma_dich_vu"], cd["ma_phong_ban"], luot,
                          cd["thanh_tien"], "Thu tiền", vao, ra, gui=False))
        cd["trang_thai"] = "Đã thu"
    _gui_thu(phieu)
    if rows:
        _post("fact_chi_dinh_dich_vu", rows)
    tong = sum(c["thanh_tien"] for c in rows)
    # Hoàn ứng phần tạm ứng thừa ở một phần các đợt — loại phiếu thứ ba của danh
    # mục, để nhánh "không tính vào doanh thu" có dữ liệu chạy qua bằng cả hai loại.
    if rows and random.random() < 0.4:
        _thu(now, bn, None, dt["ma_phong_ban"], luot,
             float(round(tong * 0.15, -3)), "Hoàn ứng", vao, ra)
    print(f"  → [M06] quyết toán #{luot} · {s['ten']} · {len(rows)} dòng · {tong:,.0f}đ")
    _lap_ho_so_bhyt(s, tong)


def _du_dieu_kien_ra_vien(s: dict) -> bool:
    """Đợt này đã nằm đủ lâu để ra viện chưa.

    ⚠️ KHÔNG CHO RA VIỆN NGAY TRONG NGÀY, và đây là chỗ quyết định con số doanh thu
    có hợp lý hay không. Viện phí nội trú chỉ ghi nhận lúc QUYẾT TOÁN ra viện, nên
    "ai vào hôm nay cũng ra hôm nay" nghĩa là toàn bộ chi phí nội trú của ngày —
    kể cả những ca mổ 6–42 triệu — đổ hết vào doanh thu cùng ngày. Đo được: một
    burst 800 nhịp ra 79,3 triệu trên trần kế hoạch 16,3 triệu/ngày.

    Bộ seed cho thấy dáng đúng: ngày neo có 7 ca mổ nhưng doanh thu chỉ 14,3 triệu,
    vì 21/26 đợt nội trú CÒN NẰM — chi phí của họ chưa thành doanh thu.

    Vẫn để một phần nhỏ ra viện trong ngày (`SHORT_STAY_PROB`): điều trị ban ngày /
    tiểu phẫu là có thật, và nếu chặn tuyệt đối thì ngày đầu chạy simulator sẽ không
    có lấy một hồ sơ BHYT nào để màn đối soát hiển thị.
    """
    gio = _mins(s["dt"]["time_nhap_vien_dt"], _iso()) / 60
    if not (gio >= LOS_MIN_GIO or (gio >= 2 and random.random() < SHORT_STAY_PROB)):
        return False
    # TRẦN DOANH THU NGÀY nằm ở ĐÂY, vì đây mới là nơi doanh thu nội trú được ghi
    # nhận. Đợt nào quyết toán xong sẽ vượt trần thì HOÃN SANG NGÀY SAU — bệnh nhân
    # nằm thêm, không có đồng nào bị cắt dở. Đó cũng là cách duy nhất giữ được bất
    # biến `thanh_tien = đơn giá × số lượng`: cắt phiếu theo trần là vỡ ngay.
    #
    # Chặn TRƯỚC khi quyết toán chứ không sau: một ca thay van tim 42 triệu vượt
    # trần ngày (16,3 triệu) chỉ bằng một dòng, nên "chặn sau khi đã vượt" như bản
    # cũ không giúp gì — số đã nằm trong kho rồi.
    d = _now().date()
    tran = _tran_doanh_thu(d)
    if tran <= 0:
        return True
    du_kien = sum(float(c["thanh_tien"]) for c in _chi_dinh_cua_luot.get(
        s["dt"]["luot_dieu_tri_id"], []))
    return _so_du_doanh_thu(d)["tong"] + du_kien <= tran


def _tick_m02() -> None:
    free = len(BEDS_ALL) - len(_beds_busy)
    crowded = free <= len(BEDS_ALL) * BED_HEADROOM
    if not _stays or (random.random() < ADMIT_PROB and not crowded):
        _m02_admit()
        return
    s = random.choice(_stays)
    # Kín giường thì thôi đổi giường (đổi không giải phóng được ô nào), ưu tiên ra viện.
    if random.random() < 0.3 and not crowded:
        _m02_transfer(s)
    elif _du_dieu_kien_ra_vien(s):
        _m02_discharge(s)


# ══════════════════════════════════════════════════════════════════════════════
# M03 — Cận lâm sàng (XN · CĐHA · PACS)
# ══════════════════════════════════════════════════════════════════════════════
def _xn_value(xn: dict) -> tuple[float | None, str | None, bool, bool]:
    """(giá trị số, giá trị chữ, bất thường, nguy kịch) cho một chỉ số XN.

    XN không có khoảng tham chiếu (cấy máu, cấy nước tiểu) là chỉ số ĐỊNH TÍNH —
    trả `gia_tri_text`, không phải số. Đừng ép ra số cho chúng: màn hình CLS đọc
    `gia_tri_so` để vẽ, và một số bịa ra cho "Cấy máu" là dữ liệu sai chứ không
    phải dữ liệu demo.
    """
    lo, hi = _f(xn["ref_low"]), _f(xn["ref_high"])
    if lo is None or hi is None:
        duong = random.random() < 0.15
        return None, ("Dương tính" if duong else "Âm tính"), duong, False

    crit = CRITICAL.get(xn["ma_dv_xn"])
    c_lo = _f(crit["critical_low"]) if crit else None
    c_hi = _f(crit["critical_high"]) if crit else None
    span = hi - lo
    r = random.random()

    if r < CRITICAL_PROB and (c_lo is not None or c_hi is not None):
        if c_hi is not None and (c_lo is None or random.random() < 0.5):
            return round(c_hi * random.uniform(1.05, 1.4), 2), None, True, True
        return round(max(0.0, c_lo * random.uniform(0.5, 0.9)), 2), None, True, True
    if r < ABNORMAL_PROB:
        v = (hi + span * random.uniform(0.05, 0.35)) if random.random() < 0.5 \
            else (lo - span * random.uniform(0.05, 0.35))
        return round(max(0.0, v), 2), None, True, False
    return round(random.uniform(lo, hi), 2), None, False, False


def _nguoi_duoc_chi_dinh(w: dict | None) -> tuple | None:
    """(bệnh nhân, khoa, bác sĩ, lượt nội trú, lượt khám) cho một chỉ định CLS.

    HAI NGUỒN HỢP LỆ, KHÔNG CÓ NGUỒN THỨ BA:
      · `w` — lượt khám ngoại trú vừa được bác sĩ chỉ định CLS (M01 gọi sang).
      · một đợt NỘI TRÚ đang nằm — xét nghiệm tại giường, chi phí vào đợt.

    Bản cũ bốc `random.choice(PATIENTS)` + `random.choice(DEPT_ALL)`, nên phiếu XN
    thuộc về những người không có mặt trong viện và khoa chỉ định chẳng liên quan
    tới nơi họ đang nằm. Trả None khi không có nguồn nào — nhịp đó bỏ, không bịa.
    """
    if w is not None:
        v = w["row"]
        return v["benh_nhan_ma"], v["ma_phong_ban"], v["ma_nhan_vien"], None, w
    if not _stays:
        return None
    s = random.choice(_stays)
    dt = s["dt"]
    return dt["ma_benh_nhan"], dt["ma_phong_ban"], dt["ma_bac_si_dt"], \
        dt["luot_dieu_tri_id"], None


def _m03_order_xn(w: dict | None = None) -> None:
    nguon = _nguoi_duoc_chi_dinh(w)
    if nguon is None:
        return
    bn, khoa, bs, luot, visit = nguon
    ten = visit["row"]["benh_nhan_ten"] if visit else bn
    bs = bs or random.choice(BS_DIEU_TRI)
    phieu = f"PCDSIM{_now():%Y%m%d%H%M%S}{_n('pcd'):02d}"
    t0 = _iso()
    rows = []
    for xn in random.sample(XN_LIST, random.randint(1, 3)):
        crit = CRITICAL.get(xn["ma_dv_xn"])
        rows.append({
            "id_kq_xn": _id("kq_xn"),
            "ma_benh_nhan": bn,
            "ma_xn": xn["ma_dv_xn"],
            "ma_bs_dieu_tri": bs,
            "ma_khoa_cd": khoa,
            "ma_trang_thai_cls": "TT_XN_CD",       # Đã chỉ định
            "date_key_chi_dinh": _day_key(),
            "date_key_tra_kq": None,
            "ma_mau": None,
            "ma_phieu_cd": phieu,
            "gia_tri_so": None,
            "gia_tri_text": None,
            "don_vi": xn["don_vi"],
            # Ngưỡng CHỤP tại thời điểm chỉ định — cố ý copy vào fact, không join lại dim.
            "ref_low": _f(xn["ref_low"]),
            "ref_high": _f(xn["ref_high"]),
            "critical_low": _f(crit["critical_low"]) if crit else None,
            "critical_high": _f(crit["critical_high"]) if crit else None,
            "is_critical": None,
            "is_abnormal": None,
            "t_chi_dinh": t0,
            "t_lay_mau": None,
            "t_thuc_hien": None,
            "t_tra_kq": None,
            "tat_phut": None,
        })
    if _post("fact_ket_qua_xn", rows):
        _xn.append({"rows": rows, "ten": ten, "visit": visit, "luot": luot,
                    "khoa": khoa, "bs": bs})
        noi = f" · nội trú #{luot}" if luot else ""
        print(f"  → [M03] chỉ định XN {phieu} · {ten} · {len(rows)} chỉ số{noi}")


def _xn_len_luot_kham(grp: dict, xn_tt: int, cot: str) -> None:
    """Đẩy trạng thái XN NGƯỢC LÊN lượt khám đã chỉ định nó.

    ĐÂY LÀ MỐI NỐI M03 → M01 mà bản cũ không có. `fact_kham_chua_benh` có sẵn 5 cột
    dành riêng cho nhánh cận lâm sàng (`trang_thai_xn_id`, `time_lay_mau`,
    `time_chay_may_xn`, `time_tra_ket_qua_xn`, và `time_chi_dinh_cls` do M01 ghi),
    nhưng không hàm nào từng ghi vào chúng — nên hai ô "Chờ CLS"/"Nhận KQ" của
    care_status và ba bước giữa của phễu M01 vĩnh viễn rỗng.

    Cập nhật ở đây thì một phiếu XN chạy máy trong M03 làm ĐÚNG lượt khám đó nhích
    một bước ở M01. Hai màn hình nói cùng một câu chuyện vì chúng đọc cùng một sự kiện.
    """
    w = grp.get("visit")
    if w is None:
        return
    v = w["row"]
    v["trang_thai_xn_id"] = xn_tt
    if cot:
        v[cot] = _iso()
    _post("fact_kham_chua_benh", [v])


def _m03_step_xn(grp: dict | None = None) -> None:
    grp = grp or random.choice(_xn)
    st = grp["rows"][0]["ma_trang_thai_cls"]
    nxt = {"TT_XN_CD": "TT_XN_LM", "TT_XN_LM": "TT_XN_TH", "TT_XN_TH": "TT_XN_KQ"}[st]
    for r in grp["rows"]:
        r["ma_trang_thai_cls"] = nxt
        if nxt == "TT_XN_LM":
            r["t_lay_mau"] = _iso()
            r["ma_mau"] = f"MAUSIM{_now():%Y%m%d%H%M%S}"
        elif nxt == "TT_XN_TH":
            r["t_thuc_hien"] = _iso()
        else:
            r["t_tra_kq"] = _iso()
            r["date_key_tra_kq"] = _day_key()
            so, txt, abn, crit = _xn_value(next(
                x for x in XN_LIST if x["ma_dv_xn"] == r["ma_xn"]))
            r.update({"gia_tri_so": so, "gia_tri_text": txt,
                      "is_abnormal": abn, "is_critical": crit})
            # TAT của XN tính từ LÚC LẤY MẪU (t0 của spec), không phải lúc chỉ định.
            r["tat_phut"] = _mins(r["t_lay_mau"], r["t_tra_kq"]) if r["t_lay_mau"] else None
    # RỜI HÀNG ĐỢI TRƯỚC KHI POST, không phải sau — và không phụ thuộc POST có
    # thành công hay không. Các dòng ở trên đã bị đổi sang TT_XN_KQ rồi; để phiếu
    # nằm lại trong `_xn` khi POST hỏng thì lượt sau tra bảng chuyển trạng thái
    # bằng chính TT_XN_KQ và ném KeyError, giết cả tiến trình vì một lỗi mạng.
    # (Đã sập đúng như vậy lúc backfill 28/07.) Các stepper khác đều gỡ vô điều
    # kiện — chỗ này là ngoại lệ duy nhất, nay thống nhất lại.
    if nxt == "TT_XN_KQ":
        _xn.remove(grp)
    ok = _post("fact_ket_qua_xn", grp["rows"])
    if not ok:
        return
    if nxt == "TT_XN_KQ":
        cr = sum(1 for r in grp["rows"] if r["is_critical"])
        extra = f" · {cr} chỉ số NGUY KỊCH" if cr else ""
        print(f"  ↻ [M03] trả KQ XN · {grp['ten']} · TAT {grp['rows'][0]['tat_phut']}′{extra}")
        _xn_len_luot_kham(grp, XN_TT_TRA_KQ, "time_tra_ket_qua_xn")
        # Chi phí xét nghiệm — một dòng cho mỗi chỉ số, đúng mã danh mục viện phí.
        for r in grp["rows"]:
            cd = _chi_dinh(_now(), r["ma_benh_nhan"], f"DV_{r['ma_xn']}",
                           grp["khoa"], grp["bs"], grp["luot"])
            if cd and grp.get("visit"):
                grp["visit"]["cd"].append(cd)
        # KẾT QUẢ NGUY KỊCH TRÊN BỆNH NHÂN NỘI TRÚ ⇒ ĐỢT ĐÓ LÀ NGUY KỊCH.
        # Bản cũ rút `is_nguy_kich` bằng một `random.random() < 0.12` rời rạc, nên
        # bệnh nhân "nguy kịch" của M02 không có lấy một chỉ số bất thường nào ở
        # M03, còn ca có Troponin vượt ngưỡng thì vẫn hiện là ổn định.
        if cr and grp["luot"]:
            s = next((x for x in _stays
                      if x["dt"]["luot_dieu_tri_id"] == grp["luot"]), None)
            if s and not s["dt"]["is_nguy_kich"]:
                s["dt"]["is_nguy_kich"] = True
                _post("fact_dieu_tri", [s["dt"]])
                print(f"  ↻ [M02] #{grp['luot']} · {s['ten']} → NGUY KỊCH (KQ XN vượt ngưỡng)")
    else:
        label = {"TT_XN_LM": "đã lấy mẫu", "TT_XN_TH": "đang chạy máy"}[nxt]
        print(f"  ↻ [M03] XN {grp['ten']} → {label}")
        # MỐC thì cập nhật, TRẠNG THÁI thì GIỮ NGUYÊN "Chờ xét nghiệm".
        #
        # Cột `trang_thai_xn_id` trên lượt khám là trạng thái NHÌN TỪ PHÒNG KHÁM:
        # với bác sĩ đang chờ kết quả thì "đã lấy mẫu" hay "đang chạy máy" đều là
        # đang chờ. Và care_status chỉ có hai ô cho nhánh này ('Chờ xét nghiệm' và
        # 'Đã trả kết quả'), nên đẩy lượt sang mã 2/3 là làm nó RƠI KHỎI CẢ SÁU Ô —
        # đo được: ô "Chờ CLS" về 0 trong khi vẫn có người đang chờ thật.
        # Bộ seed cũng vậy: 355 lượt mã 6, 28 lượt mã 4, mã 2/3 mỗi loại đúng 1 dòng.
        # Diễn biến chi tiết của mẫu nằm ở `fact_ket_qua_xn.ma_trang_thai_cls` —
        # đó mới là nơi phễu mẫu của M03 đọc.
        _xn_len_luot_kham(grp, XN_TT_CHO,
                          "time_lay_mau" if nxt == "TT_XN_LM" else "time_chay_may_xn")


def _m03_order_cdha(w: dict | None = None) -> None:
    nguon = _nguoi_duoc_chi_dinh(w)
    if nguon is None:
        return
    bn, khoa, _, luot, visit = nguon
    ten = visit["row"]["benh_nhan_ten"] if visit else bn
    dv = random.choice(CDHA_LIST)
    row = {
        "id_cdha": _id("cdha"),
        "ma_benh_nhan": bn,
        "ma_dv_cdha": dv["ma_dv_cdha"],
        "ma_modality": dv["ma_modality"],
        "ma_bs_doc": random.choice(BS_DOC),
        "ma_khoa_cd": khoa,
        "ma_trang_thai": "TT_HA_CD",              # Đã chỉ định
        "date_key_chi_dinh": _day_key(),
        "date_key_tra_kq": None,
        "ma_phieu_cd": f"PCDSIM{_now():%Y%m%d%H%M%S}{_n('pcd'):02d}",
        "accession_number": f"ACCSIM{_now():%Y%m%d}{_n('acc'):05d}",
        "t_chi_dinh": _iso(),
        "t_thuc_hien": None,
        "t_tra_kq": None,
        "tat_phut": None,
    }
    if _post("fact_cdha", [row]):
        _cdha.append({"row": row, "ten": ten, "dv": dv["ten_dv_cdha"],
                      "visit": visit, "luot": luot, "khoa": khoa})
        print(f"  → [M03] chỉ định CĐHA · {ten} · {dv['ten_dv_cdha']}")


def _m03_step_cdha() -> None:
    g = random.choice(_cdha)
    r = g["row"]
    if r["ma_trang_thai"] == "TT_HA_CD":
        r["ma_trang_thai"] = "TT_HA_TH"
        r["t_thuc_hien"] = _iso()
        label = "đang chụp"
    else:
        r["ma_trang_thai"] = "TT_HA_KQ"
        r["t_tra_kq"] = _iso()
        r["date_key_tra_kq"] = _day_key()
        # TAT của CĐHA: chỉ định → trả KQ (công thức chốt ở cuối bảng spec M03).
        r["tat_phut"] = _mins(r["t_chi_dinh"], r["t_tra_kq"])
        _cdha.remove(g)
        label = f"trả KQ · TAT {r['tat_phut']}′"
    if _post("fact_cdha", [r]):
        print(f"  ↻ [M03] CĐHA {g['ten']} · {g['dv']} → {label}")
    if r["ma_trang_thai"] == "TT_HA_KQ":
        cd = _chi_dinh(_now(), r["ma_benh_nhan"], f"DV_{r['ma_dv_cdha']}",
                       g["khoa"], r["ma_bs_doc"], g["luot"])
        if cd and g.get("visit"):
            g["visit"]["cd"].append(cd)


def _m03_pacs() -> None:
    """Điểm dung lượng PACS của KHUNG GIỜ hiện tại.

    PK là (date_key, time_key) nên mỗi khung giờ chỉ có MỘT dòng — ghi lại cùng
    khung là cập nhật, không phình bảng. Bộ seed chốt 4 khung 0/600/1200/1800,
    simulator bám đúng khung đó để đường biểu đồ liền mạch.
    """
    global _pacs_gb
    slot = max(s for s in (0, 600, 1200, 1800) if s <= _now().hour * 100)
    tong = 20000.0
    if _pacs_gb == 0.0:
        _pacs_gb = round(random.uniform(0.58, 0.62) * tong, 2)
    _pacs_gb = round(min(tong, _pacs_gb + random.uniform(0.5, 4.0)), 2)
    if _post("fact_pacs_storage", [{
        "date_key": _day_key(),
        "time_key": slot,
        "dung_luong_da_dung_gb": _pacs_gb,
        "tong_dung_luong_gb": tong,
        "ty_le_su_dung": round(_pacs_gb / tong * 100, 2),
    }]):
        print(f"  ↻ [M03] PACS khung {slot:04d} · {_pacs_gb:.0f}/{tong:.0f} GB")


def _tick_m03() -> None:
    """Nhịp M03 CHỈ ĐẨY TIẾP việc đã có, cộng với chỉ định tại giường cho nội trú.

    Chỉ định của bệnh nhân NGOẠI TRÚ không sinh ở đây nữa — nó sinh từ `_m01_step`
    khi bác sĩ quyết chỉ định CLS, vì đó mới là nơi việc đó thật sự xảy ra. Nhịp
    này chỉ còn hai việc: đẩy phiếu đang dở, và chỉ định thêm cho người đang nằm.
    """
    r = random.random()
    if r < 0.12:
        _m03_pacs()
        return
    if r < 0.12 + (1 - 0.12) * 0.65:        # nhánh XN (nhiều hơn CĐHA như thực tế)
        moi = _stays and len(_xn) < MAX_XN and random.random() < ORDER_CLS_PROB
        if moi or not _xn:
            _m03_order_xn()
        else:
            _m03_step_xn()
        return
    moi = _stays and len(_cdha) < MAX_CDHA and random.random() < ORDER_CLS_PROB
    if moi or not _cdha:
        _m03_order_cdha()
    else:
        _m03_step_cdha()


# ══════════════════════════════════════════════════════════════════════════════
# M04 — Phẫu thuật & gây mê
# ══════════════════════════════════════════════════════════════════════════════
def _pick(pool: list[str], used: set[str]) -> str | None:
    """Bốc một nhân sự chưa đứng vai nào khác trong cùng kíp."""
    free = [x for x in pool if x not in used]
    if not free:
        return None
    x = random.choice(free)
    used.add(x)
    return x


def _m04_start() -> None:
    """Vào mổ MỘT bệnh nhân ĐANG NẰM NỘI TRÚ — không mổ người ngoài viện.

    Mối nối M02 → M04. Bản cũ bốc `random.choice(PATIENTS)` và `random.choice(DEPT_ALL)`,
    nên ca mổ thuộc về người không có giường nào, ở một khoa chẳng liên quan, và chi
    phí PTTT không rơi vào đợt điều trị nào để quyết toán. Chính bộ seed đã ghi rõ
    nguyên tắc này trong `gen_hanh_trinh`: "ca mổ ở M04 CHẮC CHẮN thuộc một bệnh
    nhân đang có giường ở M02".
    """
    free = [r for r in PHONG_MO if r not in _rooms_busy]
    if not free:
        print("  · [M04] hết phòng mổ trống, bỏ qua")
        return
    # Chỉ những đợt đang nằm, bệnh nhân chưa ở phòng mổ khác, và CHƯA MỔ TRONG ĐỢT NÀY.
    #
    # ⚠️ `da_mo` không phải chi tiết vụn. Thiếu nó thì M04 cứ bốc lại chính vài bệnh
    # nhân đang nằm: đo được 25 ca mổ trên 8 người trong một burst — có người bị mổ
    # ba lần trong một đợt điều trị. Và vì chi phí PTTT là 4–42 triệu mỗi ca, nó thổi
    # doanh thu ngày lên 221 triệu trên trần kế hoạch 16,3 triệu. Bộ seed cũng theo
    # luật này: mỗi đợt nội trú có mổ thì đúng MỘT ca (`gen_hanh_trinh`).
    ung_vien = [s for s in _stays
                if _o_dau.get(s["dt"]["ma_benh_nhan"]) == "noi_tru" and not s.get("da_mo")]
    if not ung_vien:
        return
    s = random.choice(ung_vien)
    room = random.choice(free)
    p = {"ma": s["dt"]["ma_benh_nhan"], "ten": s["ten"]}
    # Dịch vụ mổ SUY TỪ KHOA đang nằm (`PT_THEO_KHOA` của bộ seed). Bốc trong cả 8
    # dịch vụ thì ra "thay van tim ở khoa Nhi" và "mổ lấy thai" cho bệnh nhân nam —
    # khoa thì đã đúng chuyên khoa rồi nhưng ca mổ vẫn nói ngược lại.
    khoa_mo = s["dt"]["ma_phong_ban"]
    ma_dv = random.choice(PT_THEO_KHOA.get(khoa_mo) or [d["ma_dv_phau_thuat"] for d in DV_PT])
    dv = next(d for d in DV_PT if d["ma_dv_phau_thuat"] == ma_dv)
    # Vào mổ NGAY, không lùi 10–120 phút: mốc bắt đầu phải nằm sau giờ nhập viện của
    # chính đợt đó, lùi ngẫu nhiên thì ca mổ có thể bắt đầu trước khi bệnh nhân vào viện.
    t0 = _iso()
    ca_id = f"PTSIM{_now():%Y%m%d}{_NOW0:%H%M}-{_n('pt'):03d}"
    kip: set[str] = set()
    ca_pp = random.choice(PP_THEO_DICH_VU[ma_dv])
    # GRAIN của fact_phau_thuat là (ca × vật tư): 22 cột cấp ca LẶP LẠI trên mỗi
    # dòng vật tư. Dựng phần cấp ca một lần rồi nhân ra, đúng như bên gửi thật.
    ca = {
        "ca_phau_thuat_id": ca_id,
        "benh_nhan_ma": p["ma"],
        "benh_nhan_ten": p["ten"],
        # Khoa của CHÍNH ĐỢT NỘI TRÚ, không bốc lại: khoa trên ca mổ là khoa chỉ
        # định mổ, và nó phải khớp nơi bệnh nhân đang nằm.
        "ma_phong_ban": s["dt"]["ma_phong_ban"],
        "ma_phong_mo": room,
        "ma_dich_vu": dv["ma_dv_phau_thuat"],
        "ten_dich_vu": dv["ten_dv_phau_thuat"],
        "phuong_phap_pttt": ca_pp,
        "phuong_phap_vo_cam": random.choice(VO_CAM_THEO_DICH_VU[ma_dv]),
        "time_bat_dau_phau_thuat": t0,
        "time_ket_thuc_phau_thuat": None,        # NULL = ĐANG MỔ
        "time_tieu_chuan_phau_thuat": _i(dv["time_tieu_chuan_phau_thuat"]),
        "ma_trang_thai_phong_mo": 3,             # 3 = Đang mổ
        "bac_si_pt": _pick(BS_PT, kip),
        "phu_mo_1": _pick(BS_PT + DIEU_DUONG, kip),
        "phu_mo_2": _pick(DIEU_DUONG, kip) if random.random() < 0.6 else None,
        "bac_si_gay_me": _pick(BS_GM, kip),
        "phu_me_1": _pick(KTV + DIEU_DUONG, kip),
        "phu_me_2": _pick(KTV, kip) if random.random() < 0.4 else None,
        "dieu_duong": _pick(DIEU_DUONG, kip),
        "ma_tt_tai_bien": 0,
        "ma_tinh_trang_tv": 0,
        "ngay_key": _day_key(datetime.fromisoformat(t0)),
    }
    # Vật tư là HỆ QUẢ của ca mổ, không bốc ngẫu nhiên trong danh mục: ca nội soi
    # dùng bộ nội soi + trocar, ca mổ mở dùng dao mổ + chỉ khâu, thoát vị bẹn có
    # lưới nhân tạo. Dùng lại đúng bảng luật của bộ seed (`gen_vat_tu`) để hai
    # nguồn dữ liệu không nói ngược nhau — bốc ngẫu nhiên thì bảng kiểm kê hiện
    # cảnh "mổ mở tiêu hao trocar".
    noi_soi = "soi" in ca_pp.lower()
    muc = list(VT_CHUNG) + VT_THEO_PP["noi_soi" if noi_soi else "mo_mo"] \
        + VT_DAC_THU.get(ma_dv, [])
    _sl = {}
    for _ma, _lo, _hi in muc:
        _sl[_ma] = _sl.get(_ma, 0) + random.randint(_lo, _hi)
    vts = [vt for vt in VAT_TU if vt["ma_vat_tu"] in _sl]
    rows = [{**ca,
             "ma_vtth_phong_mo": vt["ma_vat_tu"],
             "dvt": vt["dvt_ma"],
             "so_luong_vtth": float(_sl[vt["ma_vat_tu"]])} for vt in vts]
    vt_rows = [{
        "vat_tu_ca_mo_id": f"{ca_id}-{i:02d}",
        "ca_phau_thuat_id": ca_id,
        "ma_vat_tu": vt["ma_vat_tu"],
        "ten_vat_tu": vt["ten_vat_tu"],
        "so_luong": int(rows[i - 1]["so_luong_vtth"]),
        "dvt_ma": vt["dvt_ma"],
    } for i, vt in enumerate(vts, 1)]

    if _post("fact_phau_thuat", rows) and _post("fact_vat_tu_phau_thuat", vt_rows):
        _rooms_busy.add(room)
        _giu(p["ma"], "phong_mo")
        s["da_mo"] = True
        _ors.append({"rows": rows, "ten": p["ten"], "dv": dv["ten_dv_phau_thuat"],
                     "stay": s, "vt": vt_rows})
        print(f"  → [M04] vào mổ {ca_id} · {p['ten']} · {dv['ten_dv_phau_thuat']} · {room}")


def _m04_finish() -> None:
    o = random.choice(_ors)
    tb = random.choices([0, 1, 2, 3], weights=[1 - TAI_BIEN_PROB, 0.5, 0.3, 0.2])[0] \
        if random.random() < TAI_BIEN_PROB else 0
    tv = random.choice([1, 2]) if random.random() < TU_VONG_PROB else 0
    end = _iso()
    for r in o["rows"]:
        r["time_ket_thuc_phau_thuat"] = end
        r["ma_trang_thai_phong_mo"] = 1          # 1 = Vệ sinh (mổ xong, dọn phòng)
        r["ma_tt_tai_bien"] = tb
        r["ma_tinh_trang_tv"] = tv
    # Rời hàng đợi vô điều kiện, cùng lý do với `_m03_step_xn`: `_don_dep_cuoi_ngay`
    # chạy `while _ors` nên một ca không bao giờ rời được là VÒNG LẶP VÔ TẬN, chứ
    # không chỉ là mất một dòng.
    ca = o["rows"][0]
    room = ca["ma_phong_mo"]
    _rooms_busy.discard(room)
    _ors.remove(o)
    s = o["stay"]
    bn = ca["benh_nhan_ma"]
    # Mổ xong thì bệnh nhân VỀ LẠI GIƯỜNG, trừ khi tử vong trên bàn mổ.
    if tv:
        _nha(bn)
    else:
        _giu(bn, "noi_tru")
    if not _post("fact_phau_thuat", o["rows"]):
        return
    phut = _mins(ca["time_bat_dau_phau_thuat"], end)
    chuan = ca["time_tieu_chuan_phau_thuat"]
    note = " · TAI BIẾN" if tb else ""
    note += " · TỬ VONG" if tv else ""
    print(f"  ↻ [M04] {ca['ca_phau_thuat_id']} kết thúc · {phut}′/{chuan}′ · trả {room}{note}")

    # ── Chi phí ca mổ: dịch vụ PTTT + vật tư đã dùng, vào ĐÚNG đợt nội trú ────
    luot = s["dt"]["luot_dieu_tri_id"]
    _chi_dinh(_now(), bn, ca["ma_dich_vu"], ca["ma_phong_ban"], ca["bac_si_pt"], luot)
    for v in o["vt"]:
        _chi_dinh(_now(), bn, v["ma_vat_tu"], ca["ma_phong_ban"], ca["bac_si_pt"],
                  luot, float(v["so_luong"]))
        # ĐÚNG THỨ ĐÃ DÙNG, ĐÚNG SỐ LƯỢNG — hàng đợi này là thứ M07 trừ tồn theo.
        # Bản cũ để M07 bốc 1–4 lô ngẫu nhiên, nên ca mổ dùng vật tư A mà kho trừ
        # vật tư B: xuất kho không bao giờ đối chiếu được với tiêu hao.
        _kho_cho_xuat.append((v["ma_vat_tu"], float(v["so_luong"])))

    # Tai biến phẫu thuật LÀ MỘT SỰ CỐ Y KHOA. Bản cũ để M10 rút riêng một xác suất
    # nên hai bảng không bao giờ nói về cùng một ca, và biểu đồ an toàn người bệnh
    # không truy được về bất kỳ việc gì đã xảy ra.
    if tb or tv:
        _m10_ghi_su_co(
            khoa=ca["ma_phong_ban"],
            nang="NC3" if tv else ("NC2" if tb >= 2 else "NC1"),
            mo_ta=f"Tai biến trong ca phẫu thuật {ca['ca_phau_thuat_id']} "
                  f"({ca['ten_dich_vu']})" + (" — người bệnh tử vong" if tv else ""))
    if tv:
        # Tử vong trên bàn mổ thì đợt nội trú KẾT THÚC ở đây, không nằm tiếp.
        _m02_discharge(s)


def _tick_m04() -> None:
    moi = not _ors or (len(_ors) < MAX_OR and random.random() < OR_START_PROB)
    (_m04_start if moi else _m04_finish)()


# ══════════════════════════════════════════════════════════════════════════════
# M07 — Kho thuốc & VTYT
# ══════════════════════════════════════════════════════════════════════════════
def _tick_m07() -> None:
    """Xuất kho ĐÚNG NHỮNG THỨ VỪA ĐƯỢC DÙNG, theo hàng đợi `_kho_cho_xuat`.

    PK ghép (ngay_key, ma_kho, ma_thuoc_vtyt, so_lo) nên đây là GHI ĐÈ dòng chốt
    của ngày đó — đúng nghĩa "tồn tại thời điểm này", không phải thêm dòng. Cộng
    dồn nhiều dòng cho cùng một lô trong một ngày là đếm tồn thành bội số.

    ⚠️ NGUỒN CỦA SỐ XUẤT LÀ TIÊU HAO THẬT, không phải một số ngẫu nhiên.
    Vật tư của ca mổ vừa kết thúc (`_m04_finish`) và thuốc vừa kê cho bệnh nhân
    (`_m01_step`, `_m02_discharge`) đẩy vào `_kho_cho_xuat`; nhịp này rút ra và trừ
    đúng mặt hàng đó. Nhờ vậy "thuốc/vật tư xuất kho" của M07 đối chiếu được với
    "thuốc/vật tư bán ra" của M06 và với `fact_vat_tu_phau_thuat` của M04 — ba
    module dùng chung một bộ mã, nay dùng chung cả một dòng sự kiện.

    Hàng đợi rỗng thì trừ nhẹ vài lô như HAO HỤT / XUẤT LẺ thường ngày, và nói rõ
    trong log là "xuất lẻ" để không ai nhầm nó với tiêu hao có chứng từ.
    """
    ngay = _day_key()
    goc = TON_THEO_NGAY.get(ngay)
    if not goc:
        print(f"  · [M07] bộ seed không có lát cắt tồn kho cho ngày {ngay}, bỏ qua")
        return
    # Trạng thái tồn tách theo ngày: backfill ngày hôm qua không được tiêu vào
    # lát cắt của hôm nay, hai ngày là hai lần chốt độc lập.
    cur_day = _ton.setdefault(ngay, {})
    if not cur_day:
        for r in goc:
            cur_day[(r["ma_kho"], r["ma_thuoc_vtyt"], r["so_lo"])] = {
                "ngay_key": ngay, "ma_thuoc_vtyt": r["ma_thuoc_vtyt"],
                "ma_kho": r["ma_kho"], "so_lo": r["so_lo"],
                "han_su_dung": r["han_su_dung"], "sl_ton_kho": _f(r["sl_ton_kho"])}
    rows, nhan = [], "xuất kho theo tiêu hao"
    if _kho_cho_xuat:
        # Mỗi nhịp rút tối đa 4 yêu cầu — kho không xuất cả ngày trong một lần.
        for _ in range(min(4, len(_kho_cho_xuat))):
            ma, sl = _kho_cho_xuat.pop(0)
            # Trừ vào LÔ CÒN HÀNG của mặt hàng đó. Không có lô nào (mặt hàng ngoài
            # danh mục kho) thì bỏ yêu cầu — bịa ra một lô mới là dựng tồn không có thật.
            lo = [k for k, r in cur_day.items()
                  if k[1] == ma and (r["sl_ton_kho"] or 0) > 0]
            if not lo:
                continue
            r = cur_day[random.choice(lo)]
            r["sl_ton_kho"] = round(max(0.0, (r["sl_ton_kho"] or 0.0) - sl), 2)
            rows.append(dict(r))
    else:
        nhan = "xuất lẻ/hao hụt"
        for k in random.sample(list(cur_day), min(len(cur_day), random.randint(1, 3))):
            r = cur_day[k]
            cur = r["sl_ton_kho"] or 0.0
            if cur <= 0:
                continue
            # Xuất 0.5–2% tồn hiện có, tối thiểu 1 đơn vị — đủ để đường tồn nhúc
            # nhích mà không làm cạn kho sau vài chục nhịp.
            out = max(1.0, round(cur * random.uniform(0.005, 0.02)))
            r["sl_ton_kho"] = round(max(0.0, cur - out), 2)
            rows.append(dict(r))
    if rows and _post("fact_ton_kho_snapshot", rows):
        ten = ", ".join(f"{r['ma_thuoc_vtyt']}@{r['ma_kho']}→{r['sl_ton_kho']:.0f}" for r in rows)
        print(f"  ↻ [M07] {nhan} {len(rows)} lô · {ten}")


# ══════════════════════════════════════════════════════════════════════════════
# M06 · Viện phí & BHYT — KHÔNG CÒN TICK NÀO TỰ SINH TIỀN
# ══════════════════════════════════════════════════════════════════════════════
# Tiền của module này KHÔNG sinh ở đây nữa. Phiếu thu sinh tại nơi dịch vụ hoàn
# thành (`_thu_ngoai_tru` lúc khám xong, `_quyet_toan` lúc ra viện) và hồ sơ BHYT
# lập tại nơi đợt điều trị kết thúc (`_lap_ho_so_bhyt`). Nhịp M06 chỉ còn một việc
# duy nhất: ĐẨY HỒ SƠ ĐÃ LẬP đi tiếp trên đường của nó tới BHXH.
#
# Vì sao bỏ hẳn `_m06_thu_ngan()` cũ: nó bốc một dịch vụ bất kỳ trong danh mục rồi
# lập phiếu, nên mỗi phiếu là một khoản tiền KHÔNG ỨNG VỚI VIỆC GÌ. Không truy được
# về lượt khám nào, không khớp khoa nào, `luot_dieu_tri_id` luôn NULL, và bảng chi
# phí `fact_chi_dinh_dich_vu` thì đứng im ở ngày seed trong khi doanh thu vẫn chạy —
# hai vế của cùng một nghiệp vụ trôi xa nhau mãi.
#
# Vì sao bỏ hẳn `_m06_ra_soat()` cũ: nó bịa `time_vao_vien`/`time_ra_vien` lùi 4–12
# ngày, ICD ngẫu nhiên, `luot_dieu_tri_id` NULL và `tong_chi` là một số bốc từ
# 3–48 triệu. Hồ sơ như vậy không truy được về đợt điều trị nào — trong khi hồ sơ
# của bộ seed thì "bấm vào là truy được tới từng dòng chi phí" (`_gen_ho_so_bhyt`).

# Tỷ lệ hồ sơ RPA quét ra LỖI. 30% là con số của bộ seed (15/56 dòng có lỗi ≈ 27%).
# Để 100% thì màn hình nói rằng mọi hồ sơ đều sai — không ai còn tin bảng cảnh báo.
RPA_LOI_PROB = float(os.environ.get("SIM_RPA_LOI_PROB", "0.3"))
# Tỷ lệ hồ sơ bị BHXH TỪ CHỐI khi có kết quả. Hồ sơ RPA đã bắt lỗi thì rủi ro bị
# từ chối cao hơn hẳn — đó chính là điều làm card "Sai lệch RPA phát hiện" có ý
# nghĩa: nó cảnh báo trước những hồ sơ sắp bị xuất toán.
TU_CHOI_PROB_SACH = float(os.environ.get("SIM_TU_CHOI_PROB", "0.06"))
TU_CHOI_PROB_LOI = float(os.environ.get("SIM_TU_CHOI_PROB_LOI", "0.35"))


def _lap_ho_so_bhyt(s: dict, tong_chi: float) -> None:
    """Lập hồ sơ BHYT CHO ĐÚNG ĐỢT ĐIỀU TRỊ VỪA RA VIỆN.

    Gọi từ `_quyet_toan`, nên mọi con số ở đây đều là số đã có thật:
        `luot_dieu_tri_id`  — đợt vừa đóng
        `time_vao_vien` / `time_ra_vien` — mốc thật của đợt đó
        `tong_chi`  — cộng từ chính các dòng `fact_chi_dinh_dich_vu` của đợt
        `bhxh_de_nghi_tt` / `bn_tu_tra` — chia theo ĐÚNG cơ cấu chi trả của đối tượng

    HAI BẤT BIẾN — sai một cái là card RPA đọc ra một con số vô nghĩa:

        tong_chi = bhxh_de_nghi_tt + bn_tu_tra
        so_tien_rui_ro CHỈ CÓ NGHĨA KHI kq_ra_soat <> 'OK'

    Cái thứ hai là bẫy #7 của `m06/common/repository.py`: hồ sơ sạch mà vẫn điền
    `so_tien_rui_ro` thì mọi phép cộng "trần cả cột" ở nơi khác sẽ báo động cho
    những hồ sơ không có vấn đề gì. Hồ sơ OK ở đây để NULL cả ba cột lỗi.

    CHỈ NGƯỜI CÓ BẢO HIỂM MỚI CÓ HỒ SƠ. Người khám dịch vụ không có gì để rà soát,
    dựng hồ sơ cho họ là làm sai mẫu số của card "Đối soát BHYT".

    Hồ sơ vừa lập thì CHƯA GỬI: `time_gui_ho_so` và `time_BHXH_tra_ket_qua` đều
    trống, `lan_nop_dau` NULL (chưa nộp lần nào thì không thể là "lần nộp đầu"),
    trạng thái CHUA_GUI. Ba mốc còn lại do `_tick_m06` lấp dần.
    """
    dt = s["dt"]
    bn = dt["ma_benh_nhan"]
    if _doi_tuong(bn) not in DOI_TUONG_BHYT or tong_chi <= 0:
        return
    now = _now()
    co_loi = random.random() < RPA_LOI_PROB
    # Chỉ bệnh nhân BHYT tới được đây (xem `DOI_TUONG_BHYT`), nên `bh_tu` luôn 0.
    bhyt, _bh_tu, bn_tra, _, _ = _tach_tien(tong_chi, _doi_tuong(bn))
    row = {
        # Tiền tố RSSIM để `--cleanup` xoá đúng dòng của simulator.
        "ma_ho_so": f"RSSIM-{now:%Y%m%d}-{_n('ra_soat'):05d}",
        "ma_benh_nhan": bn,
        "ma_phong_ban": dt["ma_phong_ban"],
        "ma_benh_chinh": _icd_cua(bn),
        "doi_tuong_key": _doi_tuong(bn),
        "ma_nhan_vien": random.choice(GIAM_DINH),
        "luot_dieu_tri_id": dt["luot_dieu_tri_id"],
        "time_vao_vien": dt["time_nhap_vien_dt"],
        "time_ra_vien": dt["time_ra_vien"],
        "tong_chi": float(tong_chi),
        "bhxh_de_nghi_tt": bhyt,
        "bn_tu_tra": bn_tra,
        "kq_ra_soat": KQ_CAN_SUA if co_loi else "OK",
        # NGÀY ĐỐI SOÁT = bây giờ. Đây là mốc neo của card RPA và của bảng cảnh báo.
        "time_doi_soat": _iso(),
        "time_gui_ho_so": None,
        "lan_nop_dau": None,
        "trang_thai_hien_tai": "CHUA_GUI",
        "time_BHXH_tra_ket_qua": None,
    }
    if co_loi:
        loi, de_xuat = random.choice(LOI_RPA)
        # Tiền rủi ro là một PHẦN của tổng chi (2–12%), không phải một số rời rạc:
        # tỷ lệ lệch "Khoa Nội-01 lệch 1,2%" trên card chính là thương của hai cột
        # này, nên bốc ngẫu nhiên độc lập sẽ cho ra những tỷ lệ như 340%.
        row["so_tien_rui_ro"] = round(tong_chi * random.uniform(0.02, 0.12), -3)
        row["loi_RPA"] = loi
        row["de_xuat"] = de_xuat
    else:
        # Hồ sơ SẠCH: để trống cả ba cột lỗi (bẫy #7).
        row["so_tien_rui_ro"] = None
        row["loi_RPA"] = None
        row["de_xuat"] = None

    if _post("fact_ra_soat_ho_so_bhyt", [row]):
        _ho_so.append(row)
        if co_loi:
            print(f"  → [M06] RPA {row['ma_ho_so']} · đợt #{dt['luot_dieu_tri_id']} · "
                  f"LỖI: rủi ro {row['so_tien_rui_ro']:,.0f}đ / tổng chi {tong_chi:,.0f}đ")
        else:
            print(f"  → [M06] RPA {row['ma_ho_so']} · đợt #{dt['luot_dieu_tri_id']} · hồ sơ sạch")


def _tick_m06() -> None:
    """Đẩy MỘT hồ sơ BHYT tiến 1 bước: CHƯA GỬI → ĐANG XỬ LÝ → CHẤP NHẬN/TỪ CHỐI.

    Hồ sơ BHYT là accumulating snapshot — MỘT dòng đi qua ba mốc, upsert theo
    `ma_ho_so`. Ba trạng thái sau không phải thứ có sẵn lúc lập hồ sơ mà là kết quả
    của quá trình, nên phải đẩy dần chứ không điền một lượt.

    Không có hồ sơ nào đang chờ thì nhịp này KHÔNG làm gì — và đó là hành vi đúng:
    chưa ai ra viện thì chưa có hồ sơ nào để gửi. Bản cũ ở đây lập phiếu thu ngẫu
    nhiên để "màn hình có số", chính là thứ đã làm doanh thu rời khỏi nghiệp vụ.
    """
    cho = [h for h in _ho_so if h["trang_thai_hien_tai"] in ("CHUA_GUI", "DANG_XU_LY")]
    if not cho:
        return
    h = random.choice(cho)
    if h["trang_thai_hien_tai"] == "CHUA_GUI":
        h["time_gui_ho_so"] = _iso()
        # `lan_nop_dau` = TRUE nghĩa là hồ sơ chưa từng bị trả về. Hồ sơ RPA đã bắt
        # lỗi thì khả năng phải nộp lại cao hơn — clean claim rate đếm đúng cột này.
        h["lan_nop_dau"] = random.random() > (0.35 if h["kq_ra_soat"] != "OK" else 0.08)
        h["trang_thai_hien_tai"] = "DANG_XU_LY"
        nhan = "đã gửi BHXH"
    else:
        p_tu_choi = TU_CHOI_PROB_LOI if h["kq_ra_soat"] != "OK" else TU_CHOI_PROB_SACH
        tu_choi = random.random() < p_tu_choi
        h["time_BHXH_tra_ket_qua"] = _iso()
        h["trang_thai_hien_tai"] = "TU_CHOI" if tu_choi else "CHAP_NHAN"
        nhan = "BHXH TỪ CHỐI" if tu_choi else "BHXH chấp nhận"
        _ho_so.remove(h)
    if _post("fact_ra_soat_ho_so_bhyt", [h]):
        print(f"  ↻ [M06] hồ sơ {h['ma_ho_so']} → {nhan}")


# ══════════════════════════════════════════════════════════════════════════════
# M10 · An toàn người bệnh — mỗi tick ghi nhận MỘT sự cố
# ══════════════════════════════════════════════════════════════════════════════
def _tick_m10() -> None:
    """Ghi nhận 1 sự cố y khoa (`fact_su_co_y_khoa`).

    `phan_loai_su_co` LÀ CỘT DẪN XUẤT từ `ma_loai_su_co` (NC0 → Near-miss, còn
    lại → Sự cố) và spec cố ý bắt bên gửi khai tường minh — `tools/seed_check.py`
    có bất biến canh đúng cặp này, nên tính sai ở đây là bộ kiểm bắt được ngay.
    Đừng "đơn giản hoá" bằng cách gán cứng một giá trị.

    KHÔNG gắn `ma_benh_nhan`: spec cố ý không có cột đó — báo cáo an toàn người
    bệnh là kênh phi trừng phạt, gắn định danh vào thì không ai dám báo cáo nữa.

    `time_deadline_xu_ly` là HẠN CHÓT hoàn thành RCA, đặt 30 ngày kể từ lúc ghi
    nhận. Sự cố vừa báo thì trạng thái luôn là "đang điều tra" — các trạng thái
    sau là kết quả của quá trình xử lý, không phải thứ có sẵn lúc báo cáo.
    """
    _m10_ghi_su_co()


def _khoa_dang_hoat_dong() -> str:
    """Một khoa ĐANG CÓ NGƯỜI BỆNH ở đó — nơi sự cố có thể xảy ra thật.

    Bản cũ `random.choice(DEPT_ALL)`, nên sự cố rơi cả vào những khoa không có một
    bệnh nhân nào trong ngày. Biểu đồ "sự cố theo khoa" của M10 vì thế không đối
    chiếu được với khối lượng việc của chính khoa đó — mà đó lại đúng là câu hỏi
    đầu tiên người đọc đặt ra khi nhìn biểu đồ ấy.
    """
    khoa = [s["dt"]["ma_phong_ban"] for s in _stays]
    khoa += [w["row"]["ma_phong_ban"] for w in _visits]
    return random.choice(khoa) if khoa else random.choice(DEPT_ALL)


def _m10_ghi_su_co(khoa: str | None = None, nang: str | None = None,
                   mo_ta: str | None = None) -> None:
    """Ghi một sự cố. Gọi không tham số = sự cố tự phát; có tham số = HỆ QUẢ của một
    việc đã xảy ra (hiện dùng cho tai biến phẫu thuật — xem `_m04_finish`)."""
    ma_loai = nang or random.choices(
        LOAI_SU_CO, weights=[TRONG_SO_SU_CO.get(m, 1) for m in LOAI_SU_CO])[0]
    if ma_loai not in LOAI_SU_CO:       # mức nặng lạ (danh mục đổi) → về mức có thật
        ma_loai = LOAI_SU_CO[-1]
    now = _now()
    stt = _n("su_co")
    row = {
        # Tiền tố SCSIM để `--cleanup` xoá đúng dòng của simulator.
        "id_su_co": f"SCSIM{now:%Y%m%d%H%M%S}-{stt:04d}",
        # DẪN XUẤT, không bốc ngẫu nhiên — xem docstring.
        "phan_loai_su_co": "Near-miss" if ma_loai == "NC0" else "Sự cố",
        "ma_loai_su_co": ma_loai,
        "ma_trang_thai_RCA": RCA_MOI,
        "ma_phong_ban": khoa or _khoa_dang_hoat_dong(),
        "mo_ta_su_co": mo_ta or random.choice(MO_TA_SU_CO),
        "time_ghi_nhan_su_co": _iso(),
        "time_deadline_xu_ly": (now + timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%S"),
    }
    if _post("fact_su_co_y_khoa", [row]):
        print(f"  → [M10] sự cố {row['id_su_co']} · {ma_loai} "
              f"({row['phan_loai_su_co']}) · {row['ma_phong_ban']}")


# ══════════════════════════════════════════════════════════════════════════════
TICKS = {"m01": _tick_m01, "m02": _tick_m02, "m03": _tick_m03,
         "m04": _tick_m04, "m06": _tick_m06, "m07": _tick_m07, "m10": _tick_m10}


def _tick() -> None:
    mods = [m for m in MODULES if m in TICKS]
    TICKS[random.choices(mods, weights=[WEIGHTS[m] for m in mods])[0]]()


def _dong_so_tu_kho(ngay: date) -> None:
    """Đóng sổ một ngày bằng cách đọc việc CÒN DỞ TỪ KHO, không từ bộ nhớ.

    `_don_dep_cuoi_ngay` chỉ dọn được thứ lần chạy NÀY tạo ra. Backfill bị Ctrl+C
    hay chết giữa chừng thì ngày đó nằm lại vĩnh viễn với ca "đang mổ", phiếu XN
    "chưa trả kết quả", lượt "đang chờ khám" — trạng thái bất khả thi ở một ngày
    đã qua, và nó bơm thẳng vào các KPI tồn đọng. Hàm này lấy đúng những dòng đó
    từ Trino rồi POST lại bản đã hoàn tất.

    CHỈ ĐỘNG VÀO DÒNG CỦA SIMULATOR (prefix SIM-/PTSIM, khoá >= ID_MIN). Dòng dở
    dang của bộ seed là chủ ý của bộ seed, không phải rác.

    KHÔNG đụng nội trú: bệnh nhân nằm viện vắt qua đêm là chuyện thường.
    """
    import trino
    cur = trino.dbapi.connect(
        host=os.environ.get("SIM_TRINO_HOST", "192.168.100.60"),
        port=int(os.environ.get("SIM_TRINO_PORT", "8080")),
        user=os.environ.get("SIM_TRINO_USER", "hdos"),
    ).cursor()
    S = os.environ.get("SIM_SILVER", "hdos_silver.hdos_silver")
    d = ngay.isoformat()

    def lay(table: str, cols: list[str], where: str) -> list[dict]:
        cur.execute(f"SELECT {', '.join(cols)} FROM {S}.{table} WHERE {where}")
        return [dict(zip(cols, r)) for r in cur.fetchall()]

    def iso(v):
        return None if v is None else v.strftime("%Y-%m-%dT%H:%M:%S")

    # Giờ đóng sổ: rải 17:00–19:30 để các mốc không dính cục vào một phút.
    def muon() -> datetime:
        return datetime.combine(ngay, datetime.min.time()) + timedelta(
            hours=17, minutes=random.randint(0, 150))

    # Danh sách cột lấy từ CHÍNH hợp đồng ingest (`/ingest/tables`), không chép tay:
    # đó là nguồn sự thật mà bên gửi thật cũng đọc, nên thêm cột ở schemas.py là
    # hàm này tự theo, không có bản sao nào để quên cập nhật.
    with urllib.request.urlopen(f"{API_BASE}/api/v1/ingest/tables", timeout=20) as r:
        C = {t["table"]: t["fields"] for t in json.loads(r.read())}

    # ── M01: lượt chưa khám xong ──
    cols = C.get("fact_kham_chua_benh")
    if cols:
        rows = lay("fact_kham_chua_benh", cols,
                   f"so_kham_benh_id LIKE 'SIM-%' AND date(time_dang_ky_kham) = date '{d}' "
                   f"AND (trang_thai_kham_id IS NULL OR trang_thai_kham_id <> 3)")
        for r in rows:
            t = muon()
            for k in ("time_dang_ky_kham", "time_bat_dau_kham", "time_chi_dinh_cls",
                      "time_lay_mau", "time_chay_may_xn", "time_tra_ket_qua_xn",
                      "time_ra_ylenh", "time_thanh_toan", "time_xuat_thuoc", "time_hoan_thanh"):
                r[k] = iso(r[k]) if not isinstance(r[k], str) else r[k]
            r["trang_thai_kham_id"] = 3
            r["time_bat_dau_kham"] = r["time_bat_dau_kham"] or iso(t - timedelta(minutes=40))
            r["time_ra_ylenh"] = r["time_ra_ylenh"] or iso(t - timedelta(minutes=20))
            r["time_thanh_toan"] = r["time_thanh_toan"] or iso(t - timedelta(minutes=10))
            r["time_xuat_thuoc"] = r["time_xuat_thuoc"] or iso(t - timedelta(minutes=4))
            r["time_hoan_thanh"] = iso(t)
            r["trang_thai_ylenh_thuoc"] = r["trang_thai_ylenh_thuoc"] or "Đã xuất thuốc"
            r["ma_tt_thanh_toan"] = r["ma_tt_thanh_toan"] or 3
            r["ma_nhan_vien"] = r["ma_nhan_vien"] or random.choice(BS_DIEU_TRI)
            r["is_phan_cong_KCB"] = True
        if rows:
            _post("fact_kham_chua_benh", rows)
        print(f"  ↻ [đóng sổ {d}] {len(rows):3d} lượt khám → Đã khám xong")

    # ── M03 XN: phiếu chưa trả kết quả ──
    cols = C.get("fact_ket_qua_xn")
    if cols:
        rows = lay("fact_ket_qua_xn", cols,
                   f"id_kq_xn >= {ID_MIN} AND date(t_chi_dinh) = date '{d}' AND t_tra_kq IS NULL")
        for r in rows:
            t = muon()
            for k in ("t_chi_dinh", "t_lay_mau", "t_thuc_hien", "t_tra_kq"):
                r[k] = iso(r[k]) if not isinstance(r[k], str) else r[k]
            r["t_lay_mau"] = r["t_lay_mau"] or iso(t - timedelta(minutes=random.randint(50, 90)))
            r["t_thuc_hien"] = r["t_thuc_hien"] or iso(t - timedelta(minutes=random.randint(20, 45)))
            r["t_tra_kq"] = iso(t)
            r["date_key_tra_kq"] = int(ngay.strftime("%Y%m%d"))
            r["ma_trang_thai_cls"] = "TT_XN_KQ"
            xn = next((x for x in XN_LIST if x["ma_dv_xn"] == r["ma_xn"]), None)
            if xn:
                so, txt, abn, crit = _xn_value(xn)
                r.update({"gia_tri_so": so, "gia_tri_text": txt,
                          "is_abnormal": abn, "is_critical": crit})
            r["tat_phut"] = _mins(r["t_lay_mau"], r["t_tra_kq"])
        if rows:
            _post("fact_ket_qua_xn", rows)
        print(f"  ↻ [đóng sổ {d}] {len(rows):3d} phiếu XN → Trả kết quả")

    # ── M03 CĐHA: ca chưa trả kết quả ──
    cols = C.get("fact_cdha")
    if cols:
        rows = lay("fact_cdha", cols,
                   f"id_cdha >= {ID_MIN} AND date(t_chi_dinh) = date '{d}' AND t_tra_kq IS NULL")
        for r in rows:
            t = muon()
            for k in ("t_chi_dinh", "t_thuc_hien", "t_tra_kq"):
                r[k] = iso(r[k]) if not isinstance(r[k], str) else r[k]
            r["t_thuc_hien"] = r["t_thuc_hien"] or iso(t - timedelta(minutes=random.randint(25, 60)))
            r["t_tra_kq"] = iso(t)
            r["date_key_tra_kq"] = int(ngay.strftime("%Y%m%d"))
            r["ma_trang_thai"] = "TT_HA_KQ"
            r["tat_phut"] = _mins(r["t_chi_dinh"], r["t_tra_kq"])
        if rows:
            _post("fact_cdha", rows)
        print(f"  ↻ [đóng sổ {d}] {len(rows):3d} ca CĐHA → Trả kết quả")

    # ── M04: ca còn "đang mổ" ──
    cols = C.get("fact_phau_thuat")
    if cols:
        rows = lay("fact_phau_thuat", cols,
                   f"ca_phau_thuat_id LIKE 'PTSIM%' AND date(time_bat_dau_phau_thuat) = date '{d}' "
                   f"AND time_ket_thuc_phau_thuat IS NULL")
        theo_ca: dict[str, datetime] = {}
        for r in rows:
            for k in ("time_bat_dau_phau_thuat", "time_ket_thuc_phau_thuat"):
                r[k] = iso(r[k]) if not isinstance(r[k], str) else r[k]
            # Mọi dòng vật tư của CÙNG một ca phải có cùng giờ kết thúc — chúng là
            # 22 cột cấp ca lặp lại, lệch nhau là mâu thuẫn ngay trong một ca.
            ca = r["ca_phau_thuat_id"]
            if ca not in theo_ca:
                bd = datetime.fromisoformat(r["time_bat_dau_phau_thuat"])
                theo_ca[ca] = bd + timedelta(minutes=random.randint(40, 180))
            r["time_ket_thuc_phau_thuat"] = iso(theo_ca[ca])
            r["ma_trang_thai_phong_mo"] = 2          # 2 = Sẵn sàng (đã dọn xong)
        if rows:
            _post("fact_phau_thuat", rows)
        print(f"  ↻ [đóng sổ {d}] {len(theo_ca):3d} ca mổ → kết thúc ({len(rows)} dòng vật tư)")


def _reset_trang_thai() -> None:
    """Xoá trạng thái trong bộ nhớ trước khi mô phỏng một ngày khác.

    Không có bước này thì giường/phòng mổ mà ngày hôm trước đang chiếm vẫn bị coi
    là bận sang ngày sau, và backfill nhiều ngày liên tiếp sẽ hết chỗ dần.
    """
    _visits.clear(), _stays.clear(), _xn.clear(), _cdha.clear(), _ors.clear()
    _beds_busy.clear(), _rooms_busy.clear()
    # Sổ trung tâm cũng phải sạch: giữ lại thì bệnh nhân của ngày hôm trước vẫn bị
    # coi là "đang trong viện" và `_patient()` hết dần người rảnh sau vài ngày
    # backfill — hàng đợi cạn mà không có lỗi nào báo.
    _o_dau.clear(), _cho_nhap_vien.clear(), _ho_so.clear(), _kho_cho_xuat.clear()
    _chi_dinh_cua_luot.clear()


def _trino_cursor():
    """Cursor Trino để ĐỌC trạng thái đang mở, hoặc None nếu không dùng được.

    Đọc chứ không ghi: mọi thao tác ghi vẫn đi qua ingest API như cũ. Gói `trino`
    là tuỳ chọn (đã dùng cho `--cleanup`), thiếu nó thì simulator vẫn chạy được,
    chỉ mất khả năng biết giường nào đang có người — xem `_nap_trang_thai_dang_mo`.
    """
    try:
        import trino
    except ImportError:
        return None
    try:
        cat, _, sch = SIM_SILVER_SCHEMA.partition(".")
        return trino.dbapi.connect(
            host=os.environ.get("SIM_TRINO_HOST", "localhost"),
            port=int(os.environ.get("SIM_TRINO_PORT", "8080")),
            user=os.environ.get("SIM_TRINO_USER", "hdos"),
            catalog=cat, schema=sch,
        ).cursor()
    except Exception as e:  # noqa: BLE001 — công cụ demo, hỏng thì lùi về seed
        print(f"  [!] không kết nối được Trino để đọc trạng thái giường: {e}")
        return None


def _nap_trang_thai_dang_mo() -> None:
    """Nạp giường ĐANG CÓ NGƯỜI và lượt nội trú ĐANG MỞ từ dữ liệu thật.

    ══ VÌ SAO CẦN HÀM NÀY ══════════════════════════════════════════════════════
    `_beds_busy` và `_stays` là trạng thái TRONG BỘ NHỚ, mất sạch khi tiến trình
    kết thúc. Còn `_RUN_BLOCK` cấp cho mỗi lần chạy một dải khoá riêng nên các lần
    chạy KHÔNG ghi đè nhau mà cộng dồn. Hai điều đó cộng lại sinh ra hai lỗi:

    1. GÁN TRÙNG GIƯỜNG. Lần chạy sau khởi động với `_beds_busy` rỗng, chỉ tránh
       những giường bận theo SEED CSV, nên nó gán bệnh nhân mới vào đúng giường mà
       lần chạy trước đang dùng. Đo trên .60 ngày 30/07/2026: 55 sự kiện giường
       đang mở nhưng chỉ trên 38 giường — 11 giường có 2 người, 3 giường có 3 người.
    2. LƯỢT NỘI TRÚ KHÔNG BAO GIỜ RA VIỆN. `_stays` rỗng nên lần chạy sau không
       biết bệnh nhân của lần trước tồn tại, không thể cho họ ra viện. Số lượt đang
       mở chỉ tăng: 53 lượt trên 50 giường — nhiều bệnh nhân nội trú hơn cả số
       giường của bệnh viện, điều không thể xảy ra trên thực tế.

    Hệ quả nhìn thấy được: card "BN nội trú" vượt tổng số giường, và BOR bị kẹp
    trần 100% để khỏi hiện số vô nghĩa.

    ══ CÁCH XỬ LÝ ══════════════════════════════════════════════════════════════
    * `_beds_busy` ← MỌI giường có sự kiện còn mở (cả seed lẫn của các lần chạy
      trước). Nhờ vậy `_m02_admit` không bao giờ chọn lại giường đang có người, và
      `BED_HEADROOM` mới thật sự chặn được khi gần kín.
    * `_stays`     ← CHỈ những lượt do SIMULATOR tạo (khoá >= `ID_MIN`). Cố ý
      KHÔNG nhận các lượt của bộ seed: chúng là nền tảng ổn định của bộ demo, để
      simulator cho họ ra viện thì sau vài lần chạy bộ seed rỗng dần và không ai
      dựng lại được. Simulator chỉ dọn phần nó tạo ra.

    Đọc được thì bộ đếm tự cân bằng: nhập viện chỉ khi còn giường trống, và các
    lượt cũ đủ điều kiện ra viện nên số lượt đang mở dao động quanh trần thay vì
    trôi một chiều. Không đọc được thì lùi về `_BEDS_SEED_BUSY` như hành vi cũ và
    IN CẢNH BÁO RÕ — im lặng lùi về là cách chắc chắn nhất để lỗi này quay lại.
    """
    cur = _trino_cursor()
    if cur is None:
        _beds_busy.update(_BEDS_SEED_BUSY)
        print(f"  [!] CẢNH BÁO: không đọc được trạng thái giường thật, chỉ tránh "
              f"{len(_BEDS_SEED_BUSY)} giường bận theo seed. Có thể gán trùng giường "
              f"với dữ liệu đã có. Cài gói `trino` hoặc đặt SIM_TRINO_HOST để hết cảnh báo.")
        return

    fgt = f"{SIM_SILVER_SCHEMA}.fact_giuong_thay_doi"
    fdt = f"{SIM_SILVER_SCHEMA}.fact_dieu_tri"
    try:
        # (1) Mọi giường đang có người — nền để không gán trùng.
        cur.execute(f"SELECT DISTINCT ma_giuong_benh FROM {fgt} "
                    f"WHERE time_ket_thuc_nam IS NULL AND ma_giuong_benh IS NOT NULL")
        _beds_busy.update(r[0] for r in cur.fetchall() if r[0])

        # (2) Lượt nội trú đang mở CỦA SIMULATOR, kèm sự kiện giường còn mở mới
        # nhất của lượt đó (cần PK `thay_doi_giuong_id` để đóng sự kiện khi ra viện).
        cur.execute(
            f"SELECT d.luot_dieu_tri_id, d.ma_benh_nhan, d.ma_phong_ban, d.ma_bac_si_dt, "
            f"       d.ma_giuong_benh, CAST(d.time_nhap_vien_dt AS varchar), d.is_nguy_kich, "
            f"       g.thay_doi_giuong_id, g.loai_su_kien_giuong_id, "
            f"       g.ma_phong_ban, g.ma_giuong_benh, CAST(g.time_bat_dau_nam AS varchar) "
            f"FROM {fdt} d "
            f"JOIN (SELECT *, row_number() OVER (PARTITION BY luot_dieu_tri_id "
            f"                                   ORDER BY time_bat_dau_nam DESC, "
            f"                                            thay_doi_giuong_id DESC) rn "
            f"      FROM {fgt} WHERE time_ket_thuc_nam IS NULL) g "
            f"  ON g.luot_dieu_tri_id = d.luot_dieu_tri_id AND g.rn = 1 "
            f"WHERE d.time_ra_vien IS NULL AND d.luot_dieu_tri_id >= {ID_MIN}")
        rows = cur.fetchall()
    except Exception as e:  # noqa: BLE001 — bảng chưa có / SQL lỗi thì lùi về seed
        _beds_busy.update(_BEDS_SEED_BUSY)
        print(f"  [!] CẢNH BÁO: đọc trạng thái giường thất bại ({e}); lùi về seed.")
        return

    for (sid, bn, dept, bs, bed, t0, nk, evid, loai, ev_dept, ev_bed, ev_t0) in rows:
        # `_iso_chuan`: giữ đúng một định dạng thời gian trong cột — xem docstring.
        t0, ev_t0 = _iso_chuan(t0), _iso_chuan(ev_t0)
        _stays.append({
            "dt": {"luot_dieu_tri_id": sid, "ma_benh_nhan": bn, "ma_phong_ban": dept,
                   "ma_bac_si_dt": bs, "ma_giuong_benh": bed, "time_nhap_vien_dt": t0,
                   "trang_thai": 1, "time_ra_vien": None,
                   "so_ngay_dt": round(_mins(t0, _iso()) / 1440, 2),
                   "is_nguy_kich": bool(nk)},
            "ev": {"thay_doi_giuong_id": evid, "luot_dieu_tri_id": sid,
                   "ma_benh_nhan": bn, "loai_su_kien_giuong_id": loai,
                   "ma_phong_ban": ev_dept, "ma_giuong_benh": ev_bed,
                   "time_bat_dau_nam": ev_t0, "time_ket_thuc_nam": None,
                   "so_ngay_dt": None, "reason": "Đang nằm (nạp lại từ dữ liệu thật)"},
            "ten": bn,
        })
        # SỔ TRUNG TÂM cũng phải nhận lại: không đánh dấu thì `_patient()` coi những
        # người đang nằm là rảnh và M01 mở lượt khám ngoại trú cho chính họ — đúng
        # cái lỗi "một người hai chỗ" mà `_o_dau` sinh ra để chặn, chỉ khác là nó
        # quay lại sau mỗi lần khởi động lại tiến trình.
        _giu(bn, "noi_tru")
        _chi_dinh_cua_luot.setdefault(sid, [])
    print(f"  ↻ nạp trạng thái thật: {len(_beds_busy)}/{len(BEDS_ALL)} giường đang có "
          f"người · nhận lại {len(_stays)} lượt nội trú của simulator")


def _cleanup() -> None:
    """Xoá dữ liệu simulator ở 7 bảng có PK riêng (xem docstring đầu file)."""
    stmts = [
        ("fact_kham_chua_benh", "so_kham_benh_id LIKE 'SIM-%'"),
        ("fact_chi_dinh_dich_vu", "id_chi_dinh LIKE 'CDSIM%'"),
        ("fact_dieu_tri", f"luot_dieu_tri_id >= {ID_MIN}"),
        ("fact_giuong_thay_doi", f"thay_doi_giuong_id >= {ID_MIN}"),
        ("fact_ket_qua_xn", f"id_kq_xn >= {ID_MIN}"),
        ("fact_cdha", f"id_cdha >= {ID_MIN}"),
        ("fact_vat_tu_phau_thuat", "ca_phau_thuat_id LIKE 'PTSIM%'"),
        ("fact_phau_thuat", "ca_phau_thuat_id LIKE 'PTSIM%'"),
        # M06 · M10 — PK chuỗi mang tiền tố riêng, xoá đúng dòng simulator tạo.
        ("fact_thu_ngan", "id_thu_ngan LIKE 'TNSIM%'"),
        ("fact_ra_soat_ho_so_bhyt", "ma_ho_so LIKE 'RSSIM%'"),
        ("fact_su_co_y_khoa", "id_su_co LIKE 'SCSIM%'"),
        # Bản ghi bệnh nhân do PHIÊN BẢN CŨ của simulator tạo (nay không ghi dim nữa).
        ("dim_benh_nhan", "ma_benh_nhan LIKE 'SIMBN%'"),
    ]
    try:
        import trino
    except ImportError:
        print("Thiếu gói `trino`. Chạy tay các lệnh sau trên Trino:")
        for t, c in stmts:
            print(f"  DELETE FROM iceberg.hdos_silver.{t} WHERE {c};")
        print("\n⚠️ fact_giuong_hang_ngay_snapshot / fact_pacs_storage / "
              "fact_ton_kho_snapshot bị GHI ĐÈ chứ không thêm dòng — muốn về "
              "nguyên trạng phải `make seed-reset`.")
        return
    cur = trino.dbapi.connect(
        host=os.environ.get("SIM_TRINO_HOST", "localhost"),
        port=int(os.environ.get("SIM_TRINO_PORT", "8080")),
        user=os.environ.get("SIM_TRINO_USER", "hdos"),
    ).cursor()
    for t, c in stmts:
        try:
            cur.execute(f"DELETE FROM iceberg.hdos_silver.{t} WHERE {c}")
            cur.fetchall()
            print(f"  đã xoá dữ liệu SIM khỏi {t}")
        except Exception as e:  # noqa: BLE001 — bảng chưa tồn tại thì bỏ qua
            print(f"  [!] {t}: {e}")
    print("\n⚠️ 3 bảng snapshot (giường ngày / PACS / tồn kho) bị GHI ĐÈ chứ không "
          "thêm dòng — muốn về nguyên trạng phải `make seed-reset`.")


def _kiem_ngay_neo() -> None:
    """Đối chiếu NGÀY NEO thật của dữ liệu trên server với hôm nay.

    Vì sao phải hỏi server thay vì tin `date.today()`: bộ seed neo vào NGÀY CHẠY
    `seed-reset`, không phải hôm nay. Reset hôm qua rồi hôm nay bật simulator là
    lệch 1 ngày, và lệch đó gây HAI chuyện khác hẳn nhau:

      · `fact_giuong_hang_ngay_snapshot` — HỎNG DỮ LIỆU. PK một cột, ghi
        `ngay_key = hôm nay` lên khoá của dòng hôm qua sẽ kéo dòng đó sang ngày
        mới; ảnh chụp giường hôm qua biến mất. ⇒ tắt hẳn nhánh này.
      · Các bảng còn lại — chỉ là chuyện HIỂN THỊ. M03 neo báo cáo bằng
        `max(date(t_chi_dinh))` TRÊN TOÀN BẢNG, nên dòng đầu tiên simulator ghi
        cho hôm nay lập tức kéo ngày neo sang hôm nay, và mọi widget của module
        (phễu mẫu, TAT, critical values) chỉ còn đếm dữ liệu simulator — khối
        70/67/61 của bộ seed vẫn nằm nguyên trong kho nhưng không hiện nữa.
        Không hỏng gì, nhưng đủ làm người xem tưởng mất dữ liệu.

    Cách yên chuyện: chạy `make seed-reset` rồi bật simulator TRONG CÙNG NGÀY.
    """
    global _SNAP_OK
    try:
        with urllib.request.urlopen(f"{API_BASE}/api/v1/m03/lab/sample-pipeline", timeout=15) as r:
            ngay = json.loads(r.read()).get("ngay")
    except Exception:  # noqa: BLE001 — không đọc được thì thôi, chỉ mất lời cảnh báo
        return
    if not ngay or ngay == REAL_TODAY.isoformat():
        return
    _SNAP_OK = False
    print(f"  [!] Bộ seed trên server neo ở NGÀY {ngay}, không phải hôm nay ({REAL_TODAY}).")
    print("      → đã TẮT ghi fact_giuong_hang_ngay_snapshot (ghi vào sẽ kéo mất ảnh "
          "chụp giường của ngày cũ).")
    print("      → dữ liệu simulator sẽ kéo ngày neo của M03 sang hôm nay, các widget "
          "chỉ còn đếm phần mới.")
    print("      Muốn liền mạch: chạy `make seed-reset` rồi bật lại simulator trong cùng ngày.")


def _don_dep_cuoi_ngay() -> None:
    """Đóng nốt việc còn dở của một ngày ĐÃ QUA.

    Backfill mà bỏ giữa chừng thì ngày hôm qua vĩnh viễn có 40 lượt "đang chờ
    khám", 20 phiếu XN chưa trả kết quả và mấy ca "đang mổ" — trạng thái không
    thể tồn tại ở một ngày đã đóng sổ, và nó kéo mọi KPI tồn đọng lên sai. Một
    ngày quá khứ phải kết thúc như ngày thật: gần hết xong việc, còn lại vài ca
    chuyển tiếp.
    """
    print("  … đóng sổ cuối ngày")
    while _visits:
        _m01_step()
    # Ai đã được chỉ định nhập viện thì phải có giường trước khi sổ đóng — để lại
    # trong hàng chờ là ngày hôm qua vĩnh viễn có người "chờ nhập viện", trạng thái
    # không thể tồn tại ở một ngày đã đóng.
    while _cho_nhap_vien:
        truoc = len(_cho_nhap_vien)
        _m02_admit()
        if len(_cho_nhap_vien) == truoc:     # hết giường → thôi, không quay vô tận
            for w in _cho_nhap_vien:
                _nha(w["row"]["benh_nhan_ma"])
            _cho_nhap_vien.clear()
            break
    while _xn:
        _m03_step_xn()
    while _cdha:
        _m03_step_cdha()
    while _ors:
        _m04_finish()
    # Nội trú thì CỐ Ý để lại — bệnh nhân nằm viện vắt qua đêm là chuyện thường,
    # ép ra viện hết là ngày nào cũng sạch giường, BOR sáng hôm sau về 0. Chỉ cho ra
    # những đợt ĐÃ ĐỦ THỜI GIAN NẰM (xem `_du_dieu_kien_ra_vien`); ép thêm là dồn
    # trọn chi phí nội trú của ngày vào doanh thu ngày đó.
    for s in list(_stays):
        if _du_dieu_kien_ra_vien(s):
            _m02_discharge(s)


def _burst(ticks: int) -> None:
    """Dồn `ticks` nhịp cho HÔM NAY, ĐỒNG HỒ CHẠY từ đầu buổi tới bây giờ.

    ⚠️ ĐỒNG HỒ PHẢI CHẠY, và đây là chỗ dễ tưởng không quan trọng. Bản trước gọi
    `_tick()` liên tiếp trên đồng hồ thật, nên cả 400 nhịp rơi vào cùng một giây:
    mọi mốc bắt đầu và kết thúc bằng nhau, và mọi con số tính bằng hiệu hai mốc ra
    ĐÚNG 0 — TAT xét nghiệm 0 phút, TAT chụp chiếu 0 phút, thời gian chờ khám 0
    phút, thời gian mổ 0 phút. Các widget vẫn vẽ, chỉ là vẽ toàn số 0.

    Bản cũ giấu được lỗi này bằng cách lùi giờ ngẫu nhiên lúc TẠO (`_iso(random…)`),
    nhưng lùi ngẫu nhiên chính là thứ làm mốc của các module chỏi nhau — ca mổ bắt
    đầu trước lúc bệnh nhân nhập viện. Cho đồng hồ chạy thì mốc vừa cách nhau thật,
    vừa giữ đúng thứ tự nhân quả.

    Trải từ 06:00 (hoặc sớm hơn nếu chạy lúc rạng sáng) tới GIỜ HIỆN TẠI, nên việc
    dở dang khi kết thúc rơi đúng vào "bây giờ" — hàng đợi trông như đang chạy thật.
    """
    global _CLOCK
    het = datetime.now(_TZ_VN).replace(tzinfo=None)
    dau = min(datetime.combine(het.date(), datetime.min.time()) + timedelta(hours=6),
              het - timedelta(minutes=30))
    khoang = (het - dau) / max(ticks, 1)
    print(f"[simulator] burst {ticks} nhịp · đồng hồ chạy {dau:%H:%M} → {het:%H:%M}")
    for i in range(ticks):
        _CLOCK = dau + khoang * i
        _tick()
    _CLOCK = None
    print(f"[simulator] xong {ticks} tick.")


def _backfill(ngay: date, ticks: int, mods: list[str]) -> None:
    """Mô phỏng trọn một ngày đã qua, trải `ticks` nhịp từ 06:00 tới 18:00.

    CHỈ THÊM FACT — không xoá, không đụng dim, không chạy lại seed. Khoá của mỗi
    lần chạy nằm trong ô riêng (xem `_RUN_BLOCK`) nên chạy backfill nhiều lần cho
    cùng một ngày là CỘNG DỒN, không đè lên nhau.
    """
    global _CLOCK
    dau = datetime.combine(ngay, datetime.min.time()) + timedelta(hours=6)
    khoang = timedelta(hours=12) / max(ticks, 1)
    print(f"[backfill] {ngay} · {ticks} nhịp trải 06:00→18:00 · module={','.join(mods)}")
    for i in range(ticks):
        _CLOCK = dau + khoang * i
        _tick()
    _CLOCK = dau + timedelta(hours=12)
    _don_dep_cuoi_ngay()
    _CLOCK = None
    print(f"[backfill] xong ngày {ngay}.")


def main() -> None:
    ap = argparse.ArgumentParser(description="Simulator dòng chảy nghiệp vụ HDOS")
    ap.add_argument("--once", action="store_true", help="1 tick cho MỖI module rồi thoát")
    ap.add_argument("--burst", type=int, metavar="N",
                    help="chạy dồn N tick không nghỉ (đổ nhanh dữ liệu hôm nay)")
    ap.add_argument("--backfill", metavar="YYYY-MM-DD",
                    help="dựng trọn một ngày ĐÃ QUA (chỉ thêm fact, không xoá gì). "
                         "Lặp được: 'YYYY-MM-DD,YYYY-MM-DD' hoặc '-3' = 3 ngày gần nhất")
    ap.add_argument("--close-day", metavar="YYYY-MM-DD",
                    help="đóng sổ một ngày: đọc việc còn dở TỪ KHO rồi hoàn tất "
                         "(dùng khi backfill bị cắt ngang). Lặp được bằng dấu phẩy")
    ap.add_argument("--cleanup", action="store_true", help="xoá dữ liệu do simulator tạo")
    a = ap.parse_args()

    if a.cleanup:
        _cleanup()
        return

    if a.close_day:
        for x in a.close_day.split(","):
            _dong_so_tu_kho(date.fromisoformat(x.strip()))
        return

    mods = [m for m in MODULES if m in TICKS]
    if not mods:
        sys.exit(f"SIM_MODULES không có module hợp lệ nào (chọn trong {sorted(TICKS)})")
    print(f"[simulator] API={API_BASE} · module={','.join(mods)} · "
          f"{len(PATIENTS)} BN · {len(BEDS_ALL)} giường · hôm nay {REAL_TODAY}")
    _kiem_ngay_neo()

    # Nạp giường đang có người + lượt nội trú đang mở TRƯỚC khi sinh nhịp đầu tiên.
    # Chỉ cho chế độ chạy THẬT: `--backfill` mô phỏng ngày đã qua và tự gọi
    # `_reset_trang_thai()` cho từng ngày, nạp trạng thái của HÔM NAY vào đó sẽ làm
    # ngày quá khứ thấy giường bận bởi bệnh nhân của tương lai.
    if "m02" in mods and not a.backfill:
        _nap_trang_thai_dang_mo()

    try:
        if a.backfill:
            if a.backfill.startswith("-"):
                n = int(a.backfill[1:])
                ngays = [REAL_TODAY - timedelta(days=d) for d in range(n, 0, -1)]
            else:
                ngays = [date.fromisoformat(x.strip()) for x in a.backfill.split(",")]
            for d in ngays:
                if d >= REAL_TODAY:
                    print(f"  [!] bỏ qua {d}: backfill chỉ dành cho ngày ĐÃ QUA "
                          "(hôm nay dùng --burst / vòng lặp)")
                    continue
                _reset_trang_thai()
                _backfill(d, a.burst or 250, mods)
            return
        if a.once:
            for m in mods:
                TICKS[m]()
            return
        if a.burst:
            _burst(a.burst)
            return
        while True:
            print(f"[{_now():%H:%M:%S}] tick — khám={len(_visits)} chờ NV={len(_cho_nhap_vien)} "
                  f"nội trú={len(_stays)} XN={len(_xn)} CĐHA={len(_cdha)} mổ={len(_ors)} "
                  f"hồ sơ={len(_ho_so)} · {len(_o_dau)}/{len(PATIENTS)} BN trong viện")
            _tick()
            time.sleep(INTERVAL)
    except KeyboardInterrupt:
        print("\n[simulator] đã dừng. Dọn dữ liệu: python3 tools/simulator.py --cleanup")


if __name__ == "__main__":
    main()
