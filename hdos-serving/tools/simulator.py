#!/usr/bin/env python3
"""Simulator "chương trình đang chạy" — sinh nghiệp vụ giả rồi ingest vào 10 bảng
FACT của M01·M02·M03·M04·M07 qua ĐÚNG API ingest, để dashboard trông như đang chạy thật.

KHÔNG GHI BẢNG DIM NÀO. Mọi mã bệnh nhân / bác sĩ / giường / phòng mổ / vật tư /
mặt hàng kho đều LẤY TỪ `seed/*.csv` có sẵn — tức là đúng danh mục mà `make
seed-reset` đã nạp. Danh mục đứng yên, chỉ có fact chảy thêm, giống hệ thống thật.

Mô phỏng DÒNG CHẢY chứ không chỉ cộng số: mỗi tick hoặc MỞ một việc mới, hoặc đẩy
một việc đang dở tiến 1 bước (re-POST cùng PK — ingest upsert nên cập nhật, không
nhân đôi). Nhờ vậy các KPI "đang chờ / đang thực hiện / TAT trung bình" biến động
như hàng đợi thật.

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
CÁI GÌ ĐƯỢC SINH RA (12 bảng fact)
──────────────────────────────────────────────────────────────────────────────
  M01  fact_kham_chua_benh          đăng ký → đang khám → khám xong
  M02  fact_dieu_tri                nhập viện → (đổi giường) → ra viện
       fact_giuong_thay_doi         gán / đổi / giải phóng giường
       fact_giuong_hang_ngay_snapshot  cập nhật ô (giường × hôm nay) bị ảnh hưởng
  M03  fact_ket_qua_xn              chỉ định → lấy mẫu → chạy máy → trả KQ
       fact_cdha                    chỉ định → thực hiện → trả KQ
       fact_pacs_storage            dung lượng PACS theo khung giờ trong ngày
  M04  fact_phau_thuat              vào mổ (đang mổ) → kết thúc, kèm vật tư
       fact_vat_tu_phau_thuat       dòng vật tư của ca mổ
  M06  fact_thu_ngan                lập phiếu thu (sự kiện MỘT LẦN, không có bước)
  M07  fact_ton_kho_snapshot        xuất kho làm tồn giảm dần trong ngày
  M10  fact_su_co_y_khoa            ghi nhận sự cố / near-miss (rất thưa)

──────────────────────────────────────────────────────────────────────────────
DẤU VẾT ĐỂ DỌN — và chỗ KHÔNG dọn được
──────────────────────────────────────────────────────────────────────────────
Bảng có PK RIÊNG thì simulator dùng dải khoá riêng, `--cleanup` xoá đúng dải đó,
không đụng bộ seed:

    fact_kham_chua_benh        so_kham_benh_id LIKE 'SIM-%'
    fact_dieu_tri              luot_dieu_tri_id   >= 10_000_000_000
    fact_giuong_thay_doi       thay_doi_giuong_id >= 10_000_000_000
    fact_ket_qua_xn            id_kq_xn           >= 10_000_000_000
    fact_cdha                  id_cdha            >= 10_000_000_000
    fact_phau_thuat            ca_phau_thuat_id LIKE 'PTSIM%'
    fact_vat_tu_phau_thuat     ca_phau_thuat_id LIKE 'PTSIM%'

BA BẢNG SNAPSHOT thì KHÔNG: `fact_giuong_hang_ngay_snapshot`,
`fact_pacs_storage`, `fact_ton_kho_snapshot` có PK là (đối tượng × thời điểm),
nên simulator buộc phải GHI ĐÈ chính dòng của bộ seed — đó mới là hành vi đúng
(một giường trong một ngày chỉ có MỘT dòng; sinh khoá mới là đếm đúp giường).
Hệ quả: không có gì để xoá riêng, muốn về nguyên trạng thì `make seed-reset`.
"""

import argparse
import csv
import json
import os
import random
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from seed_build import ANCHOR  # noqa: E402  (cùng thư mục tools/, chỉ dùng stdlib)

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

EMERGENCY_PROB = float(os.environ.get("SIM_EMERGENCY_PROB", "0.08"))
NEW_VISIT_PROB = float(os.environ.get("SIM_NEW_VISIT_PROB", "0.6"))    # M01: mở mới vs đẩy tiếp
UNASSIGNED_PROB = float(os.environ.get("SIM_UNASSIGNED_PROB", "0.15"))  # lượt chưa phân công BS
MAX_BACKDATE_MIN = int(os.environ.get("SIM_MAX_BACKDATE_MIN", "20"))   # lùi giờ ĐK để có chờ thật
ADMIT_PROB = float(os.environ.get("SIM_ADMIT_PROB", "0.45"))           # M02: nhập viện vs đẩy tiếp
ORDER_CLS_PROB = float(os.environ.get("SIM_ORDER_CLS_PROB", "0.5"))    # M03: chỉ định mới vs đẩy tiếp
OR_START_PROB = float(os.environ.get("SIM_OR_START_PROB", "0.45"))     # M04: vào mổ vs kết thúc

# TRẦN HÀNG ĐỢI — back-pressure, không phải trang trí. Xác suất "mở mới" luôn cao
# hơn "đẩy tiếp" (hàng đợi mới trông có việc), nên chạy dài thì số việc dang dở
# phình vô hạn: sau vài nghìn tick có 700 lượt chờ khám và "chờ TB" leo lên hàng
# nghìn phút. Chạm trần thì tick chỉ còn được phép ĐẨY TIẾP — hàng đợi dao động
# quanh trần thay vì trôi một chiều.
MAX_VISITS = int(os.environ.get("SIM_MAX_QUEUE_KCB", "45"))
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


PATIENTS = [{"ma": r["ma_benh_nhan"], "ten": r["ten_benh_nhan"]}
            for r in _rows("dim_benh_nhan")]
DEPTS = _rows("dim_phong_ban")
DEPT_ALL = [d["ma_phong_ban"] for d in DEPTS]
# Phòng khám ngoại trú + cấp cứu là nơi phát sinh lượt khám; nhân đôi để chúng
# chiếm phần lớn lượt như thực tế, thay vì rải đều 7 khoa.
DEPT_KCB = [d["ma_phong_ban"] for d in DEPTS
            if d["loai_phong_ban"] in ("Ngoại trú", "Cấp cứu")] * 3 + DEPT_ALL

_NV = _rows("dim_nhan_vien")
BS_DIEU_TRI = [r["ma_nhan_vien"] for r in _NV if r["vai_tro"] == "BS điều trị"]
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
DOI_TUONG = _rows("dim_doi_tuong_thanh_toan")
# Thu ngân là NGƯỜI LẬP PHIẾU. Rơi về BS điều trị nếu bộ seed chưa có vai trò này —
# thà gán một nhân viên có thật còn hơn để NULL rồi màn hình hiện "—" ở cột người thu.
THU_NGAN = [r["ma_nhan_vien"] for r in _NV if r["vai_tro"] == "Kế toán viện phí"] or BS_DIEU_TRI
# Đối tượng CÓ BHYT — quyết định phiếu có phần `bhyt_tra` hay bệnh nhân trả hết.
DOI_TUONG_BHYT = {int(r["doi_tuong_key"]) for r in DOI_TUONG if r.get("nhom") == "Có BH"}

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

PTTT = ["Mổ mở", "Mổ nội soi", "Mổ nội soi robot"]
VO_CAM = ["Gây mê NKQ", "Gây tê tủy sống", "Gây tê tại chỗ", "Gây mê tĩnh mạch"]

# ── Trạng thái trong bộ nhớ ───────────────────────────────────────────────────
_seq: dict[str, int] = {}
_visits: list[dict] = []      # M01 — lượt khám chưa xong
_stays: list[dict] = []       # M02 — {"dt":…, "ev":…} lượt nội trú chưa ra viện
_beds_busy: set[str] = set()  # M02 — giường simulator đang chiếm
_xn: list[dict] = []          # M03 — phiếu XN chưa trả kết quả
_cdha: list[dict] = []        # M03 — ca CĐHA chưa trả kết quả
_ors: list[dict] = []         # M04 — {"rows": [...]} ca mổ đang mổ
_rooms_busy: set[str] = set()  # M04 — phòng mổ simulator đang dùng
_ton: dict[int, dict] = {}    # M07 — {khoá ngày: {(kho, mã, lô): dòng tồn}}
_pacs_gb = 0.0                # M03 — dung lượng PACS đã dùng, tăng dần
_SNAP_OK = True               # cho phép ghi đè ảnh chụp giường (xem `_kiem_ngay_neo`)


# ── ĐỒNG HỒ ────────────────────────────────────────────────────────────────────
# Mọi mốc thời gian đi qua `_now()`, KHÔNG gọi thẳng `datetime.now()`. Nhờ vậy
# `--backfill` chỉ cần dời một biến là cả bộ sinh chuyển sang ngày khác — không
# phải viết bản sao logic thứ hai cho "dữ liệu quá khứ", vốn là chỗ hai đường
# sinh lệch nhau lúc nào không biết.
_CLOCK: datetime | None = None      # None = đồng hồ thật


def _now() -> datetime:
    return _CLOCK if _CLOCK is not None else datetime.now()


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


def _patient() -> dict:
    return random.choice(PATIENTS)


# ══════════════════════════════════════════════════════════════════════════════
# M01 — Khám chữa bệnh
# ══════════════════════════════════════════════════════════════════════════════
def _m01_new() -> None:
    """Lượt khám MỚI ở trạng thái Đang chờ (đã lùi giờ ĐK để có số phút chờ thật)."""
    p = _patient()
    assigned = random.random() > UNASSIGNED_PROB
    v = {k: None for k in (
        "trang_thai_xn_id", "ma_tt_thanh_toan", "trang_thai_ylenh_thuoc",
        "time_bat_dau_kham", "time_chi_dinh_cls", "time_lay_mau", "time_chay_may_xn",
        "time_tra_ket_qua_xn", "time_ra_ylenh", "time_thanh_toan", "time_xuat_thuoc",
        "time_hoan_thanh")}
    v.update({
        "so_kham_benh_id": f"SIM-{_now():%Y%m%d%H%M%S}-{_n('kcb')}",
        "benh_nhan_ma": p["ma"],
        "benh_nhan_ten": p["ten"],
        "ma_nhan_vien": random.choice(BS_DIEU_TRI) if assigned else None,
        "ma_phong_ban": random.choice(DEPT_KCB),
        "trang_thai_kham_id": 1,
        "is_ca_cap_cuu": random.random() < EMERGENCY_PROB,
        "is_phan_cong_KCB": assigned,
        "trang_thai_nhap_vien": False,   # mới đăng ký, chưa khám xong → chưa quyết
        "time_dang_ky_kham": _iso(random.randint(1, MAX_BACKDATE_MIN)),
    })
    if _post("fact_kham_chua_benh", [v]):
        _visits.append(v)
        cc = " · CẤP CỨU" if v["is_ca_cap_cuu"] else ""
        pc = "" if assigned else " · CHƯA phân công BS"
        print(f"  → [M01] đăng ký {v['so_kham_benh_id']} · {p['ten']} · {v['ma_phong_ban']}{cc}{pc}")


def _m01_step() -> None:
    """Đẩy 1 lượt tiến 1 bước: Đang chờ→Đang khám, hoặc Đang khám→Đã khám."""
    v = random.choice(_visits)
    if v["trang_thai_kham_id"] == 1:
        v["trang_thai_kham_id"] = 2
        v["time_bat_dau_kham"] = _iso()
        # Vào tới bàn khám thì chắc chắn đã có bác sĩ — chốt nốt ca chưa phân công.
        if not v["ma_nhan_vien"]:
            v["ma_nhan_vien"] = random.choice(BS_DIEU_TRI)
            v["is_phan_cong_KCB"] = True
        label = "Đang khám"
    else:
        v["trang_thai_kham_id"] = 3
        v["time_ra_ylenh"] = _iso(6)
        v["time_thanh_toan"] = _iso(4)
        v["time_xuat_thuoc"] = _iso(1)
        v["trang_thai_ylenh_thuoc"] = "Đã xuất thuốc"
        v["ma_tt_thanh_toan"] = 3
        v["time_hoan_thanh"] = _iso()
        # Khám xong mới chốt được có nhập viện hay không; ca cấp cứu vào nhiều hơn.
        v["trang_thai_nhap_vien"] = random.random() < (0.35 if v["is_ca_cap_cuu"] else 0.06)
        _visits.remove(v)
        label = "Đã khám xong"
    if _post("fact_kham_chua_benh", [v]):
        print(f"  ↻ [M01] {v['so_kham_benh_id']} · {v['benh_nhan_ten']} → {label}")


def _tick_m01() -> None:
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
    free = [b for b in BEDS_ALL if b not in _beds_busy]
    if not free:
        print("  · [M02] hết giường trống, bỏ qua")
        return
    bed = random.choice(free)
    dept = BED_DEPT[bed]
    p = _patient()
    t0 = _iso(random.randint(5, 90))
    stay_id = _id("dieu_tri")
    dt = {
        "luot_dieu_tri_id": stay_id,
        "ma_benh_nhan": p["ma"],
        "ma_phong_ban": dept,
        "ma_bac_si_dt": random.choice(BS_DIEU_TRI),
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
        "reason": "Nhập viện nội trú",
    }
    if _post("fact_dieu_tri", [dt]) and _post("fact_giuong_thay_doi", [ev]):
        _beds_busy.add(bed)
        _stays.append({"dt": dt, "ev": ev, "ten": p["ten"]})
        _snapshot(bed, dept, True, p["ma"], stay_id, _hours_today(t0))
        nk = " · NGUY KỊCH" if dt["is_nguy_kich"] else ""
        print(f"  → [M02] nhập viện #{stay_id} · {p['ten']} · {dept} · giường {bed}{nk}")


def _close_event(s: dict, loai: int, reason: str) -> None:
    """Đóng sự kiện giường đang mở: điền giờ kết thúc + số ngày-giường."""
    ev = s["ev"]
    ev["time_ket_thuc_nam"] = _iso()
    ev["so_ngay_dt"] = round(_mins(ev["time_bat_dau_nam"], ev["time_ket_thuc_nam"]) / 1440, 2)
    ev["loai_su_kien_giuong_id"] = loai
    ev["reason"] = reason
    _post("fact_giuong_thay_doi", [ev])


def _m02_transfer(s: dict) -> None:
    free = [b for b in BEDS_ALL if b not in _beds_busy]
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
    s["dt"]["ma_phong_ban"] = BED_DEPT[new]
    if _post("fact_giuong_thay_doi", [s["ev"]]) and _post("fact_dieu_tri", [s["dt"]]):
        _beds_busy.add(new)
        _snapshot(new, BED_DEPT[new], True, s["dt"]["ma_benh_nhan"],
                  s["dt"]["luot_dieu_tri_id"], _hours_today(t0))
        print(f"  ↻ [M02] #{s['dt']['luot_dieu_tri_id']} · {s['ten']} đổi giường {old} → {new}")


def _m02_discharge(s: dict) -> None:
    dt = s["dt"]
    bed = dt["ma_giuong_benh"]
    dt["trang_thai"] = 0                 # 0 = xuất viện
    dt["time_ra_vien"] = _iso()
    dt["so_ngay_dt"] = round(_mins(dt["time_nhap_vien_dt"], dt["time_ra_vien"]) / 1440, 2)
    dt["is_nguy_kich"] = False           # chỉ ca CÒN NẰM mới có thể nguy kịch
    _close_event(s, 3, "Ra viện")
    if _post("fact_dieu_tri", [dt]):
        _beds_busy.discard(bed)
        _stays.remove(s)
        _snapshot(bed, BED_DEPT[bed], False, None, None,
                  _hours_today(s["ev"]["time_bat_dau_nam"]))
        print(f"  ↻ [M02] #{dt['luot_dieu_tri_id']} · {s['ten']} ra viện, trả giường {bed}")


def _tick_m02() -> None:
    free = len(BEDS_ALL) - len(_beds_busy)
    crowded = free <= len(BEDS_ALL) * BED_HEADROOM
    if not _stays or (random.random() < ADMIT_PROB and not crowded):
        _m02_admit()
        return
    s = random.choice(_stays)
    # Kín giường thì thôi đổi giường (đổi không giải phóng được ô nào), ưu tiên ra viện.
    (_m02_transfer if random.random() < 0.3 and not crowded else _m02_discharge)(s)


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


def _m03_order_xn() -> None:
    p = _patient()
    khoa = random.choice(DEPT_ALL)
    bs = random.choice(BS_DIEU_TRI)
    phieu = f"PCDSIM{_now():%Y%m%d%H%M%S}{_n('pcd'):02d}"
    t0 = _iso(random.randint(1, 25))
    rows = []
    for xn in random.sample(XN_LIST, random.randint(1, 3)):
        crit = CRITICAL.get(xn["ma_dv_xn"])
        rows.append({
            "id_kq_xn": _id("kq_xn"),
            "ma_benh_nhan": p["ma"],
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
        _xn.append({"rows": rows, "ten": p["ten"]})
        print(f"  → [M03] chỉ định XN {phieu} · {p['ten']} · {len(rows)} chỉ số")


def _m03_step_xn() -> None:
    grp = random.choice(_xn)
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
    else:
        label = {"TT_XN_LM": "đã lấy mẫu", "TT_XN_TH": "đang chạy máy"}[nxt]
        print(f"  ↻ [M03] XN {grp['ten']} → {label}")


def _m03_order_cdha() -> None:
    p = _patient()
    dv = random.choice(CDHA_LIST)
    row = {
        "id_cdha": _id("cdha"),
        "ma_benh_nhan": p["ma"],
        "ma_dv_cdha": dv["ma_dv_cdha"],
        "ma_modality": dv["ma_modality"],
        "ma_bs_doc": random.choice(BS_DOC),
        "ma_khoa_cd": random.choice(DEPT_ALL),
        "ma_trang_thai": "TT_HA_CD",              # Đã chỉ định
        "date_key_chi_dinh": _day_key(),
        "date_key_tra_kq": None,
        "ma_phieu_cd": f"PCDSIM{_now():%Y%m%d%H%M%S}{_n('pcd'):02d}",
        "accession_number": f"ACCSIM{_now():%Y%m%d}{_n('acc'):05d}",
        "t_chi_dinh": _iso(random.randint(1, 30)),
        "t_thuc_hien": None,
        "t_tra_kq": None,
        "tat_phut": None,
    }
    if _post("fact_cdha", [row]):
        _cdha.append({"row": row, "ten": p["ten"], "dv": dv["ten_dv_cdha"]})
        print(f"  → [M03] chỉ định CĐHA · {p['ten']} · {dv['ten_dv_cdha']}")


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
    r = random.random()
    if r < 0.12:
        _m03_pacs()
    elif r < 0.12 + (1 - 0.12) * 0.65:      # nhánh XN (nhiều hơn CĐHA như thực tế)
        moi = not _xn or (len(_xn) < MAX_XN and random.random() < ORDER_CLS_PROB)
        (_m03_order_xn if moi else _m03_step_xn)()
    else:
        moi = not _cdha or (len(_cdha) < MAX_CDHA and random.random() < ORDER_CLS_PROB)
        (_m03_order_cdha if moi else _m03_step_cdha)()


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
    free = [r for r in PHONG_MO if r not in _rooms_busy]
    if not free:
        print("  · [M04] hết phòng mổ trống, bỏ qua")
        return
    room = random.choice(free)
    p = _patient()
    dv = random.choice(DV_PT)
    t0 = _iso(random.randint(10, 120))
    ca_id = f"PTSIM{_now():%Y%m%d}{_NOW0:%H%M}-{_n('pt'):03d}"
    kip: set[str] = set()
    # GRAIN của fact_phau_thuat là (ca × vật tư): 22 cột cấp ca LẶP LẠI trên mỗi
    # dòng vật tư. Dựng phần cấp ca một lần rồi nhân ra, đúng như bên gửi thật.
    ca = {
        "ca_phau_thuat_id": ca_id,
        "benh_nhan_ma": p["ma"],
        "benh_nhan_ten": p["ten"],
        "ma_phong_ban": random.choice(DEPT_ALL),
        "ma_phong_mo": room,
        "ma_dich_vu": dv["ma_dv_phau_thuat"],
        "ten_dich_vu": dv["ten_dv_phau_thuat"],
        "phuong_phap_pttt": random.choice(PTTT),
        "phuong_phap_vo_cam": random.choice(VO_CAM),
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
    vts = random.sample(VAT_TU, random.randint(2, 5))
    rows = [{**ca,
             "ma_vtth_phong_mo": vt["ma_vat_tu"],
             "dvt": vt["dvt_ma"],
             "so_luong_vtth": float(random.randint(1, 6))} for vt in vts]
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
        _ors.append({"rows": rows, "ten": p["ten"], "dv": dv["ten_dv_phau_thuat"]})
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
    room = o["rows"][0]["ma_phong_mo"]
    _rooms_busy.discard(room)
    _ors.remove(o)
    if _post("fact_phau_thuat", o["rows"]):
        phut = _mins(o["rows"][0]["time_bat_dau_phau_thuat"], end)
        chuan = o["rows"][0]["time_tieu_chuan_phau_thuat"]
        note = " · TAI BIẾN" if tb else ""
        note += " · TỬ VONG" if tv else ""
        print(f"  ↻ [M04] {o['rows'][0]['ca_phau_thuat_id']} kết thúc · {phut}′/{chuan}′ · "
              f"trả {room}{note}")


def _tick_m04() -> None:
    moi = not _ors or (len(_ors) < MAX_OR and random.random() < OR_START_PROB)
    (_m04_start if moi else _m04_finish)()


# ══════════════════════════════════════════════════════════════════════════════
# M07 — Kho thuốc & VTYT
# ══════════════════════════════════════════════════════════════════════════════
def _tick_m07() -> None:
    """Xuất kho: trừ dần tồn của vài (mặt hàng × lô × kho) trong ngày đang mô phỏng.

    PK ghép (ngay_key, ma_kho, ma_thuoc_vtyt, so_lo) nên đây là GHI ĐÈ dòng chốt
    của ngày đó — đúng nghĩa "tồn tại thời điểm này", không phải thêm dòng. Cộng
    dồn nhiều dòng cho cùng một lô trong một ngày là đếm tồn thành bội số.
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
    rows = []
    for k in random.sample(list(cur_day), min(len(cur_day), random.randint(1, 4))):
        r = cur_day[k]
        cur = r["sl_ton_kho"] or 0.0
        if cur <= 0:
            continue
        # Xuất 0.5–4% tồn hiện có, tối thiểu 1 đơn vị — đủ để đường tồn đi xuống
        # thấy được trong một buổi mà không làm cạn kho sau vài chục tick.
        out = max(1.0, round(cur * random.uniform(0.005, 0.04)))
        r["sl_ton_kho"] = round(max(0.0, cur - out), 2)
        rows.append(dict(r))
    if rows and _post("fact_ton_kho_snapshot", rows):
        ten = ", ".join(f"{r['ma_thuoc_vtyt']}@{r['ma_kho']}→{r['sl_ton_kho']:.0f}" for r in rows)
        print(f"  ↻ [M07] xuất kho {len(rows)} lô · {ten}")


# ══════════════════════════════════════════════════════════════════════════════
# M06 · Thu ngân — mỗi tick lập MỘT phiếu thu
# ══════════════════════════════════════════════════════════════════════════════
def _tick_m06() -> None:
    """Lập 1 phiếu thu (`fact_thu_ngan`) cho một dịch vụ viện phí.

    KHÔNG mô phỏng dòng chảy nhiều bước như M01–M04: phiếu thu là sự kiện MỘT
    LẦN, thu xong là xong. Vì thế tick này chỉ mở mới, không có nhánh "đẩy tiếp".

    BA BẤT BIẾN TIỀN — sai một cái là mọi biểu đồ doanh thu của M06 lệch, và lệch
    im lặng vì tổng vẫn ra một con số trông hợp lý (xem `m06/common/repository.py`):

        thanh_tien = bhyt_tra + bn_tra
        bn_tra     = bncct + bntt
        la_doanh_thu chỉ TRUE với loại phiếu "Thu tiền"

    Ba loại phiếu còn lại (Tạm ứng · Hoàn ứng · Miễn giảm) là tiền bệnh nhân đưa
    vào / lấy ra, KHÔNG phải tiền dịch vụ — ghi nhận doanh thu cho chúng là đếm
    hai lần cùng một đồng. Sinh chúng với tỷ lệ nhỏ là có chủ ý: để màn hình M06
    có dữ liệu chứng minh bộ lọc `la_doanh_thu` đang hoạt động.

    `time_key` là GIỜ TRÒN (HH00). `dim_time` chỉ có 24 dòng nên join bằng phút
    khác 0 là hụt dòng và biểu đồ doanh thu theo giờ mất cột — im lặng.
    """
    p = _patient()
    dv = random.choice(DV_VIEN_PHI)
    dt_key = int(random.choice(DOI_TUONG)["doi_tuong_key"])
    now = _now()

    # 85% là phiếu thu tiền thật; phần còn lại rải cho 3 loại không tính doanh thu.
    loai = random.choices(
        ["Thu tiền", "Tạm ứng", "Hoàn ứng", "Miễn giảm"], weights=[85, 7, 4, 4])[0]
    la_dt = loai == "Thu tiền"

    tien = round(float(dv["don_gia_chuan"] or 0) * random.choice([1, 1, 1, 2]), 0)
    if dt_key in DOI_TUONG_BHYT:
        # Mức hưởng BHYT phổ biến 80/95/100%.
        bhyt = round(tien * random.choice([0.8, 0.95, 1.0]), 0)
    else:
        bhyt = 0.0
    bn = round(tien - bhyt, 0)
    # Phần bệnh nhân tự trả tách làm cùng chi trả / tự thanh toán.
    bncct = round(bn * 0.75, 0)
    bntt = round(bn - bncct, 0)

    stt = _n("thu_ngan")
    row = {
        # Tiền tố TNSIM để `--cleanup` xoá đúng dòng của simulator.
        "id_thu_ngan": f"TNSIM{now:%Y%m%d%H%M%S}-{stt:04d}",
        "date_key": _day_key(now),
        "time_key": now.hour * 100,
        "ma_benh_nhan": p["ma"],
        "ma_dich_vu": dv["ma_dich_vu"],
        "ma_phong_ban": random.choice(DEPT_KCB),
        "ma_nhan_vien": random.choice(THU_NGAN),
        "doi_tuong_key": dt_key,
        "luot_dieu_tri_id": None,
        "time_vao_vien": None,
        "time_ra_vien": None,
        "so_phieu": f"PTSIM-{now:%Y%m%d}-{stt:05d}",
        "loai_phieu": loai,
        "thanh_tien": tien,
        "bhyt_tra": bhyt,
        "bn_tra": bn,
        "bncct": bncct,
        "bntt": bntt,
        "la_doanh_thu": la_dt,
    }
    if _post("fact_thu_ngan", [row]):
        print(f"  → [M06] phiếu {row['so_phieu']} · {p['ten']} · {dv['ten_dich_vu']} · "
              f"{tien:,.0f}đ · {loai}{'' if la_dt else ' (không tính doanh thu)'}")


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
    ma_loai = random.choices(
        LOAI_SU_CO, weights=[TRONG_SO_SU_CO.get(m, 1) for m in LOAI_SU_CO])[0]
    now = _now()
    stt = _n("su_co")
    row = {
        # Tiền tố SCSIM để `--cleanup` xoá đúng dòng của simulator.
        "id_su_co": f"SCSIM{now:%Y%m%d%H%M%S}-{stt:04d}",
        # DẪN XUẤT, không bốc ngẫu nhiên — xem docstring.
        "phan_loai_su_co": "Near-miss" if ma_loai == "NC0" else "Sự cố",
        "ma_loai_su_co": ma_loai,
        "ma_trang_thai_RCA": RCA_MOI,
        "ma_phong_ban": random.choice(DEPT_ALL),
        "mo_ta_su_co": random.choice(MO_TA_SU_CO),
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
    print(f"  ↻ nạp trạng thái thật: {len(_beds_busy)}/{len(BEDS_ALL)} giường đang có "
          f"người · nhận lại {len(_stays)} lượt nội trú của simulator")


def _cleanup() -> None:
    """Xoá dữ liệu simulator ở 7 bảng có PK riêng (xem docstring đầu file)."""
    stmts = [
        ("fact_kham_chua_benh", "so_kham_benh_id LIKE 'SIM-%'"),
        ("fact_dieu_tri", f"luot_dieu_tri_id >= {ID_MIN}"),
        ("fact_giuong_thay_doi", f"thay_doi_giuong_id >= {ID_MIN}"),
        ("fact_ket_qua_xn", f"id_kq_xn >= {ID_MIN}"),
        ("fact_cdha", f"id_cdha >= {ID_MIN}"),
        ("fact_vat_tu_phau_thuat", "ca_phau_thuat_id LIKE 'PTSIM%'"),
        ("fact_phau_thuat", "ca_phau_thuat_id LIKE 'PTSIM%'"),
        # M06 · M10 — PK chuỗi mang tiền tố riêng, xoá đúng dòng simulator tạo.
        ("fact_thu_ngan", "id_thu_ngan LIKE 'TNSIM%'"),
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
    while _xn:
        _m03_step_xn()
    while _cdha:
        _m03_step_cdha()
    while _ors:
        _m04_finish()
    # Nội trú thì CỐ Ý để lại — bệnh nhân nằm viện vắt qua đêm là chuyện thường,
    # ép ra viện hết là ngày nào cũng sạch giường, BOR sáng hôm sau về 0.
    for s in list(_stays):
        if random.random() < 0.6:
            _m02_discharge(s)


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
            for i in range(a.burst):
                _tick()
            print(f"[simulator] xong {a.burst} tick.")
            return
        while True:
            print(f"[{_now():%H:%M:%S}] tick — khám={len(_visits)} nội trú={len(_stays)} "
                  f"XN={len(_xn)} CĐHA={len(_cdha)} mổ={len(_ors)}")
            _tick()
            time.sleep(INTERVAL)
    except KeyboardInterrupt:
        print("\n[simulator] đã dừng. Dọn dữ liệu: python3 tools/simulator.py --cleanup")


if __name__ == "__main__":
    main()
