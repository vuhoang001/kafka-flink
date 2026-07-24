#!/usr/bin/env python3
"""Đặc tả dữ liệu Khám chữa bệnh (M01): danh mục master + luật sinh 1 lượt khám.

Một chỗ duy nhất giữ "sự thật" về bộ datamart KCB, để `seed_kcb_50.py` (seed tĩnh
50 bản ghi/ngày) và `simulator.py` (giả realtime) không trôi khỏi nhau.

╔══════════════════════════════════════════════════════════════════════════════╗
║ MÃ NGHIỆP VỤ (KT01/XN01/TT01…) vs KHOÁ THẬT TRONG SILVER                     ║
╚══════════════════════════════════════════════════════════════════════════════╝
Spec nghiệp vụ đánh mã dạng chữ — KT01, XN03, TT02. Nhưng `hdos_silver` khai
`trang_thai_kham_id`, `trang_thai_xn_id`, `ma_tt_thanh_toan` là INT32
(xem app/modules/ingest/silver.py:TABLE_SPECS). Converter `_int()` gặp "KT01" sẽ
trả None LẶNG LẼ — ingest vẫn báo ok, cột vào bảng thành NULL, dashboard rỗng mà
không có lỗi nào để lần ra.

Nên khoá đi vào kho LUÔN LÀ SỐ; mã chữ chỉ là nhãn hiển thị, giữ ở đây để đối
chiếu với spec và in ra kèm file CSV/SQL. Đừng POST mã chữ vào cột *_id.

╔══════════════════════════════════════════════════════════════════════════════╗
║ HAI ĐỊNH NGHĨA "THỜI GIAN CHỜ" — biết trước kẻo seed xong số không khớp       ║
╚══════════════════════════════════════════════════════════════════════════════╝
1. CARD KPI (`features/kpis/repository.py`) — "Chờ khám TB" và "Chờ tối đa" CHỈ
   tính các lượt `trang_thai_kham_id = 1` của `current_date`, và đo từ
   `time_dang_ky_kham` tới **BÂY GIỜ**, không phải tới `time_bat_dau_kham`.
   ⇒ muốn card hiện 62'/71' thì các lượt ĐANG CHỜ phải đăng ký lúc `now − 62/71`.
   ⇒ con số này TRÔI: seed xong 10 phút thì trung bình thành 72'. Chạy lại seed
     để neo lại (upsert theo so_kham_benh_id nên không nhân đôi).
2. DRAWER (`waiting_patients`, `emergency_visits`, `max_waiting_by_day`) — dùng
   `date_diff(dang_ky, COALESCE(bat_dau, now))`, tức lượt ĐÃ vào khám thì đo
   bằng hiệu hai mốc thật.
`WAIT_WAITING` phục vụ (1), `WAIT_SERVED` phục vụ (2) — cả hai đều có peak 71'.
"""

from __future__ import annotations

import random
from datetime import date, datetime, time, timedelta

# ── DIM: phòng ban ────────────────────────────────────────────────────────────
# PB001 là khoa Cấp cứu — MỌI ca is_ca_cap_cuu phải trỏ về đây (luật nghiệp vụ c).
DEPTS: list[tuple[str, str]] = [
    ("PB001", "Cấp cứu"),
    ("PB002", "Sản khoa"),
    ("PB003", "Nhi khoa"),
    ("PB004", "Ung bướu"),
    ("PB005", "Tim mạch"),
    ("PB006", "Khám bệnh"),
    ("PB007", "Nội tổng hợp"),
]
EMERGENCY_DEPT = "PB001"
NON_EMERGENCY_DEPTS = [d for d, _ in DEPTS if d != EMERGENCY_DEPT]

# ── DIM: danh mục trạng thái (id số = khoá thật, mã chữ = nhãn theo spec) ──────
TRANG_THAI_KHAM: list[tuple[int, str, str]] = [
    (1, "KT01", "Đang chờ"),
    (2, "KT02", "Đang khám"),
    (3, "KT03", "Đã khám xong"),
]
KT_CHO, KT_DANG_KHAM, KT_XONG = 1, 2, 3

TRANG_THAI_XN: list[tuple[int, str, str]] = [
    (1, "XN01", "Chờ xét nghiệm"),
    (2, "XN02", "Đã lấy mẫu"),
    (3, "XN03", "Đang xét nghiệm"),
    (4, "XN04", "Đã trả kết quả"),
    (5, "XN05", "Đã duyệt KQ"),
    (6, "XN06", "Đã đăng ký khám (Không có XN)"),
]
XN_CHO, XN_LAY_MAU, XN_DANG_CHAY, XN_TRA_KQ, XN_DUYET, XN_KHONG = 1, 2, 3, 4, 5, 6

TT_THANH_TOAN: list[tuple[int, str, str]] = [
    (1, "TT01", "Chưa tạm ứng"),
    (2, "TT02", "Đã tạm ứng"),
    (3, "TT03", "Đã thanh toán"),
]
TT_CHUA_UNG, TT_DA_UNG, TT_DA_TT = 1, 2, 3

# Cột tự do (varchar) — không có dim riêng, chốt tập giá trị ở đây cho nhất quán.
YL_CHUA = "Chưa có y lệnh"
YL_DA_RA = "Đã ra y lệnh"
YL_DA_XUAT = "Đã xuất thuốc"

# ── DIM: bác sĩ NV001..NV015 (spec bắt vai_tro = 'Bác sĩ') ────────────────────
STAFF: list[tuple[str, str]] = [
    ("NV001", "Nguyễn Văn Khoa"), ("NV002", "Trần Thị Bích Hạnh"),
    ("NV003", "Lê Quang Đạo"), ("NV004", "Phạm Thị Minh Nguyệt"),
    ("NV005", "Hoàng Đức Trung"), ("NV006", "Vũ Thị Kim Oanh"),
    ("NV007", "Đặng Hữu Phước"), ("NV008", "Bùi Thị Thanh Vân"),
    ("NV009", "Đỗ Ngọc Sơn"), ("NV010", "Hồ Thị Lan Anh"),
    ("NV011", "Ngô Bá Tùng"), ("NV012", "Dương Thị Hồng Nhung"),
    ("NV013", "Lý Gia Bảo"), ("NV014", "Trịnh Thị Diệu Linh"),
    ("NV015", "Cao Minh Quân"),
]

# ── DIM: bệnh nhân BN001..BN050 ───────────────────────────────────────────────
PATIENT_NAMES: list[str] = [
    "Nguyễn Thị Hồng Đào", "Trần Văn Lâm", "Lê Thị Mỹ Duyên", "Phạm Quốc Hưng",
    "Hoàng Thị Ngọc Bích", "Vũ Đình Chiến", "Đặng Thị Thu Hiền", "Bùi Văn Thắng",
    "Đỗ Thị Kiều Trang", "Hồ Minh Nhật", "Ngô Thị Phương Thảo", "Dương Văn Tiến",
    "Lý Thị Cẩm Tú", "Trịnh Hoàng Long", "Cao Thị Bảo Ngọc", "Mai Văn Cường",
    "Đinh Thị Hải Yến", "Phan Trọng Nghĩa", "Võ Thị Kim Chi", "Huỳnh Văn Lợi",
    "Tạ Thị Ánh Tuyết", "Lương Đức Anh", "Chu Thị Hạnh Dung", "Tô Văn Sáng",
    "Đoàn Thị Mộng Thu", "Hà Quang Vinh", "Lâm Thị Ngọc Hân", "Nguyễn Bá Lộc",
    "Trần Thị Tuyết Mai", "Lê Văn Hoà", "Phạm Thị Bích Ngân", "Hoàng Văn Dũng",
    "Vũ Thị Lệ Quyên", "Đặng Minh Khôi", "Bùi Thị Xuân Đài", "Đỗ Văn Toàn",
    "Hồ Thị Diễm My", "Ngô Văn Phúc", "Dương Thị Thuý Kiều", "Lý Văn Đông",
    "Trịnh Thị Kim Yến", "Cao Văn Hải", "Mai Thị Hoài Thương", "Đinh Văn Nam",
    "Phan Thị Tú Trinh", "Võ Thanh Tùng", "Huỳnh Thị Mai Linh", "Tạ Văn Bình",
    "Lương Thị Kim Phụng", "Chu Văn Khang",
]
PATIENTS: list[tuple[str, str]] = [
    (f"BN{i:03d}", name) for i, name in enumerate(PATIENT_NAMES, start=1)
]

# ── Luật (d): thời gian chờ ───────────────────────────────────────────────────
# 16 lượt ĐANG CHỜ (KT01) — trung bình đúng 62', đỉnh đúng 71' → khớp card KPI.
WAIT_WAITING: list[int] = [71, 70, 69, 68, 67, 66, 65, 63, 62, 60, 58, 57, 55, 54, 53, 54]
assert sum(WAIT_WAITING) / len(WAIT_WAITING) == 62.0

# 34 lượt ĐÃ vào khám (14 KT02 + 20 KT03) — hiệu bat_dau − dang_ky, 15..70,
# riêng phần tử đầu đúng 71' để drawer cũng có peak "Chờ tối đa".
WAIT_SERVED: list[int] = [
    71, 68, 66, 64, 62, 60, 58, 56, 54, 52, 50, 48, 46, 44, 42, 40, 38,
    36, 34, 33, 31, 30, 29, 27, 26, 25, 23, 22, 21, 19, 18, 17, 16, 15,
]

# ── Luật (a): các chặng của timeline, đơn vị PHÚT (min, max) ──────────────────
# Thứ tự đúng bằng thứ tự nghiệp vụ, dùng cho cả dựng xuôi lẫn dựng ngược.
GAP_CLS = (5, 12)          # bat_dau        → chi_dinh_cls
GAP_LAY_MAU = (4, 10)      # chi_dinh_cls   → lay_mau
GAP_CHAY_MAY = (5, 15)     # lay_mau        → chay_may_xn
GAP_TRA_KQ = (20, 45)      # chay_may_xn    → tra_ket_qua_xn
GAP_YLENH_XN = (5, 15)     # tra_ket_qua_xn → ra_ylenh   (ca có xét nghiệm)
GAP_YLENH_TT = (8, 20)     # bat_dau        → ra_ylenh   (ca KHÔNG xét nghiệm)
GAP_THANH_TOAN = (3, 12)   # ra_ylenh       → thanh_toan
GAP_XUAT_THUOC = (4, 12)   # thanh_toan     → xuat_thuoc
GAP_HOAN_THANH = (2, 8)    # xuat_thuoc     → hoan_thanh

TIME_COLS: list[str] = [
    "time_dang_ky_kham", "time_bat_dau_kham", "time_chi_dinh_cls", "time_lay_mau",
    "time_chay_may_xn", "time_tra_ket_qua_xn", "time_ra_ylenh", "time_thanh_toan",
    "time_xuat_thuoc", "time_hoan_thanh",
]

# Mọi cột của fact, đúng thứ tự — dùng chung cho CSV header và câu INSERT.
FACT_COLS: list[str] = [
    "so_kham_benh_id", "benh_nhan_ma", "benh_nhan_ten", "ma_nhan_vien", "ma_phong_ban",
    "trang_thai_kham_id", "trang_thai_xn_id", "ma_tt_thanh_toan", "trang_thai_ylenh_thuoc",
    "is_ca_cap_cuu", "is_phan_cong_KCB", "trang_thai_nhap_vien", *TIME_COLS,
]

# Giờ sớm nhất một lượt được phép đăng ký. Dựng ngược timeline mà chạm sàn này
# thì các chặng bị NÉN LẠI (xem `_squeeze`) chứ không tràn sang hôm trước —
# tràn ngày là mất luôn dòng đó khỏi mọi filter `date(time_dang_ky_kham) = ...`.
EARLIEST_HOUR = 5


def iso(dt: datetime | None) -> str | None:
    return None if dt is None else dt.strftime("%Y-%m-%dT%H:%M:%S")


def empty_times() -> dict[str, None]:
    """10 cột time_* đều None. Pydantic khai `str | None` KHÔNG default ⇒ thiếu key
    là 422, gửi null mới hợp lệ — nên luôn khởi tạo từ đây."""
    return dict.fromkeys(TIME_COLS)


#: Chặng (phút) dẫn TỚI mỗi mốc, tính từ mốc liền trước trong `reached_cols`.
#: `time_bat_dau_kham` không có ở đây vì chặng của nó là `wait` — tham số riêng.
_GAP_TOI = {
    "time_chi_dinh_cls": GAP_CLS,
    "time_lay_mau": GAP_LAY_MAU,
    "time_chay_may_xn": GAP_CHAY_MAY,
    "time_tra_ket_qua_xn": GAP_TRA_KQ,
    "time_ra_ylenh": GAP_YLENH_XN,      # ca không xét nghiệm dùng GAP_YLENH_TT
    "time_thanh_toan": GAP_THANH_TOAN,
    "time_xuat_thuoc": GAP_XUAT_THUOC,
    "time_hoan_thanh": GAP_HOAN_THANH,
}


def reached_cols(trang_thai_kham: int, trang_thai_xn: int | None) -> list[str]:
    """Các mốc time_* mà một lượt ĐÃ ĐI QUA, theo đúng thứ tự nghiệp vụ (luật a).

    Đây là chỗ luật (b) và ràng buộc chéo khám × xét nghiệm được phát biểu MỘT
    lần: mốc nào không có trong danh sách này thì phải NULL.
    """
    cols = ["time_dang_ky_kham"]
    if trang_thai_kham == KT_CHO:
        return cols                       # Đang chờ ⇒ mọi mốc sau đăng ký NULL

    cols.append("time_bat_dau_kham")
    if trang_thai_xn is not None and trang_thai_xn != XN_KHONG:
        # XN01 mới chỉ định CLS; mỗi bậc XN mở thêm đúng một mốc. XN05 (đã duyệt)
        # dùng chung mốc cuối với XN04 — duyệt là việc của labo, không sinh mốc mới.
        cols += ["time_chi_dinh_cls", "time_lay_mau", "time_chay_may_xn",
                 "time_tra_ket_qua_xn"][:min(trang_thai_xn, XN_TRA_KQ)]
    if trang_thai_kham == KT_XONG:
        cols += ["time_ra_ylenh", "time_thanh_toan", "time_xuat_thuoc", "time_hoan_thanh"]
    return cols


def _squeeze(gaps: list[int], budget: int) -> list[int]:
    """Nén danh sách chặng cho tổng ≤ budget phút, mỗi chặng vẫn ≥ 1 phút."""
    total = sum(gaps)
    if total <= budget or total == 0:
        return gaps
    scale = max(budget / total, 0.0)
    return [max(1, round(g * scale)) for g in gaps]


def build_timeline(
    rng: random.Random,
    *,
    trang_thai_kham: int,
    trang_thai_xn: int | None,
    wait: int,
    anchor: datetime,
    floor: datetime,
) -> dict[str, str | None]:
    """Dựng 10 mốc time_* cho MỘT lượt khám, đảm bảo luật (a) + (b).

    `anchor` = thời điểm của mốc CUỐI CÙNG lượt đã đi qua, tức `reached_cols(...)[-1]`
    — `time_hoan_thanh` với KT03, mốc XN xa nhất (hoặc `time_bat_dau_kham`) với
    KT02, `time_dang_ky_kham` với KT01. Đặt anchor ở đâu thì cả lượt nằm TRƯỚC đó.

    `floor` là mốc sớm nhất `time_dang_ky_kham` được phép nhận; chuỗi dài quá thì
    nén (`_squeeze`) thay vì tràn sang ngày hôm trước.
    """
    cols = reached_cols(trang_thai_kham, trang_thai_xn)
    co_xn = "time_chi_dinh_cls" in cols

    # Chặng dẫn TỚI từng cột (cột đầu là đăng ký nên không có chặng nào trước nó).
    gaps = [wait if c == "time_bat_dau_kham" else rng.randint(*_GAP_TOI[c])
            for c in cols[1:]]
    if "time_ra_ylenh" in cols and not co_xn:
        gaps[cols.index("time_ra_ylenh") - 1] = rng.randint(*GAP_YLENH_TT)

    # Dựng NGƯỢC từ `anchor` (mốc cuối cùng đã đạt) về đăng ký. Ngược chứ không
    # xuôi vì mọi thứ cần ghim đều ở cuối: lượt đã xong phải kết thúc TRƯỚC bây
    # giờ, lượt đang chờ phải đăng ký đúng `now − wait` để card KPI khớp. Dựng
    # xuôi thì các chặng cuối trôi sang tương lai.
    gaps = _squeeze(gaps[::-1], int((anchor - floor).total_seconds() // 60))

    t = empty_times()
    t[cols[-1]] = iso(anchor)
    cur = anchor
    for col, gap in zip(cols[-2::-1], gaps, strict=True):
        cur -= timedelta(minutes=gap)
        t[col] = iso(cur)
    return t


def day_floor(ngay: date) -> datetime:
    """Mốc sớm nhất được phép đăng ký trong ngày `ngay`."""
    return datetime.combine(ngay, time(EARLIEST_HOUR, 0))


def check_timeline(row: dict) -> list[str]:
    """Soát luật (a) + (b) trên một dòng fact. Trả về danh sách lỗi (rỗng = đạt)."""
    errs: list[str] = []
    moc = [(c, row.get(c)) for c in TIME_COLS]
    filled = [(c, datetime.fromisoformat(v)) for c, v in moc if v]

    for (c1, v1), (c2, v2) in zip(filled, filled[1:], strict=False):
        if v2 < v1:
            errs.append(f"{c2} ({v2}) < {c1} ({v1}) — sai thứ tự timeline")

    # Không được "thủng lỗ": mốc sau có mà mốc trước NULL là mâu thuẫn nghiệp vụ,
    # trừ nhánh không xét nghiệm (4 mốc XN cùng NULL) — bắt riêng bằng tập dưới.
    xn_cols = {"time_chi_dinh_cls", "time_lay_mau", "time_chay_may_xn", "time_tra_ket_qua_xn"}
    seen_null = None
    for c, v in moc:
        if v is None:
            seen_null = seen_null or c
        elif seen_null and not (seen_null in xn_cols and c not in xn_cols):
            errs.append(f"{c} có giá trị nhưng {seen_null} lại NULL")

    tt = row.get("trang_thai_kham_id")
    if tt == KT_CHO and any(v for c, v in moc if c != "time_dang_ky_kham"):
        errs.append("KT01 (Đang chờ) nhưng có mốc sau đăng ký")
    if tt == KT_XONG and not row.get("time_hoan_thanh"):
        errs.append("KT03 (Đã khám xong) nhưng thiếu time_hoan_thanh")
    if tt == KT_DANG_KHAM and not row.get("time_bat_dau_kham"):
        errs.append("KT02 (Đang khám) nhưng thiếu time_bat_dau_kham")

    # Luật (c): cấp cứu chỉ ở khoa Cấp cứu; chưa phân công ⇒ chưa có bác sĩ/chưa khám.
    if row.get("is_ca_cap_cuu") and row.get("ma_phong_ban") != EMERGENCY_DEPT:
        errs.append(f"ca cấp cứu nhưng ma_phong_ban={row.get('ma_phong_ban')} ≠ {EMERGENCY_DEPT}")
    if row.get("is_ca_cap_cuu") and not row.get("is_phan_cong_KCB"):
        if row.get("ma_nhan_vien") or row.get("time_bat_dau_kham"):
            errs.append("cấp cứu CHƯA phân công nhưng đã có bác sĩ / đã bắt đầu khám")
    return errs
