#!/usr/bin/env python3
"""Sinh mock data cho 6 bảng Dimension và bắn vào API ingest.

Đóng vai "bên thứ ba" gọi `POST /api/v1/ingest/<ten_bang>` — dùng để test đường
ingest end-to-end (API → NDJSON trong raw zone → Spark đọc lên Silver) khi bên
gửi thật chưa tích hợp xong.

    # xem trước, không bắn đi đâu cả
    python tools/mockdata.py --dry-run

    # bắn vào server
    python tools/mockdata.py --base-url http://192.168.100.60:8000

    # chỉ một vài bảng, nhiều bệnh nhân hơn
    python tools/mockdata.py --tables dim_benh_nhan,dim_nhan_vien --patients 5000

Hai nhóm bảng sinh theo cách khác nhau:

* **Bảng danh mục trạng thái** (`dim_trang_thai_*`, `dim_tt_thanh_toan`) là tập
  giá trị ĐÓNG, chép đúng theo comment trong `app/modules/ingest/schemas.py`.
  Không random — random ở đây là sinh rác, không phải sinh mock.
* **Bảng thực thể** (phòng ban / nhân viên / bệnh nhân) sinh từ `app/shared/data.py`
  (DEPTS, STAFF) rồi bơm thêm cho đủ số lượng, để mock khớp với dữ liệu 21 module
  đang demo thay vì là một thế giới song song.

Random có seed cố định (`--seed`) nên chạy lại ra đúng bộ dữ liệu cũ — cần thiết
khi phải bắn lại một lô để đối soát. Lưu ý raw zone là APPEND-ONLY: chạy script
hai lần là hai file, không phải ghi đè.

Chỉ dùng stdlib (urllib) — script test không đáng để thêm dependency vào image.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent))

from app.shared.data import DEPTS, STAFF  # noqa: E402

# ── Danh mục trạng thái: tập đóng, bám đúng comment trong schemas.py ──────────

TRANG_THAI_XN = [
    "Chờ xét nghiệm",
    "Đã lấy mẫu",
    "Đang xét nghiệm",
    "Đã trả kết quả",
    "Đã duyệt KQ",
    "Đã đăng ký khám",
]

TT_THANH_TOAN = ["Chưa tạm ứng", "Đã tạm ứng", "Đã thanh toán"]

TRANG_THAI_KHAM = ["Đang chờ", "Đang khám", "Đã khám xong"]

# ── Nguyên liệu sinh dữ liệu thực thể ────────────────────────────────────────

# Phòng ban cận lâm sàng / hậu cần — DEPTS chỉ có khoa lâm sàng có giường.
PHONG_BAN_HO_TRO = [
    ("Xét nghiệm", "can_lam_sang"),
    ("Chẩn đoán hình ảnh", "can_lam_sang"),
    ("Thăm dò chức năng", "can_lam_sang"),
    ("Giải phẫu bệnh", "can_lam_sang"),
    ("Dược", "hau_can"),
    ("Vật tư - Trang thiết bị", "hau_can"),
    ("Dinh dưỡng", "hau_can"),
    ("Kiểm soát nhiễm khuẩn", "hau_can"),
    ("Khám bệnh", "lam_sang"),
    ("Cấp cứu", "lam_sang"),
    ("Phẫu thuật - Gây mê hồi sức", "lam_sang"),
    ("Kế hoạch tổng hợp", "hanh_chinh"),
    ("Tài chính - Kế toán", "hanh_chinh"),
    ("Tổ chức cán bộ", "hanh_chinh"),
    ("Công nghệ thông tin", "hanh_chinh"),
]

VAI_TRO = [
    "Bác sĩ",
    "Bác sĩ CKI",
    "Bác sĩ CKII",
    "Điều dưỡng",
    "Điều dưỡng trưởng",
    "Kỹ thuật viên xét nghiệm",
    "Kỹ thuật viên CĐHA",
    "Dược sĩ",
    "Hộ lý",
    "Nhân viên hành chính",
]

HO = ["Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Vũ", "Đặng", "Bùi", "Đỗ", "Hồ",
      "Ngô", "Dương", "Lý", "Phan", "Võ", "Đinh", "Trương", "Mai", "Cao", "Tạ"]

DEM_NAM = ["Văn", "Hữu", "Đức", "Minh", "Quang", "Thanh", "Xuân", "Bá", "Tuấn", "Công"]
DEM_NU = ["Thị", "Thu", "Ngọc", "Thanh", "Hồng", "Kim", "Diệu", "Phương", "Mai", "Hà"]

TEN_NAM = ["An", "Bình", "Cường", "Dũng", "Em", "Phong", "Giang", "Hùng", "Khánh",
           "Long", "Minh", "Nam", "Phúc", "Quân", "Sơn", "Thắng", "Tuấn", "Vinh", "Hải", "Đạt"]
TEN_NU = ["Anh", "Bích", "Cúc", "Dung", "Hà", "Hoa", "Hương", "Lan", "Linh", "Mai",
          "Nga", "Nhung", "Oanh", "Phượng", "Quỳnh", "Thảo", "Trang", "Vân", "Yến", "Chi"]

TINH = ["Hà Nội", "TP. Hồ Chí Minh", "Hải Phòng", "Đà Nẵng", "Cần Thơ", "Bắc Ninh",
        "Nam Định", "Thanh Hóa", "Nghệ An", "Thái Bình", "Hưng Yên", "Quảng Ninh"]

QUAN = ["Cầu Giấy", "Đống Đa", "Ba Đình", "Hoàn Kiếm", "Hai Bà Trưng", "Thanh Xuân",
        "Long Biên", "Hà Đông", "Nam Từ Liêm", "Bắc Từ Liêm"]


def _ho_ten(rng: random.Random) -> tuple[str, str]:
    """Trả về (họ tên, giới tính) — đệm và tên chọn theo giới cho ra tên hợp lý."""
    nam = rng.random() < 0.48
    dem = rng.choice(DEM_NAM if nam else DEM_NU)
    ten = rng.choice(TEN_NAM if nam else TEN_NU)
    return f"{rng.choice(HO)} {dem} {ten}", ("Nam" if nam else "Nữ")


# ── Generator từng bảng ──────────────────────────────────────────────────────
#
# Mỗi hàm trả về list[dict]. Ngoài các trường bắt buộc trong spec, có kèm vài
# trường phụ (ngay_sinh, gioi_tinh, khoa, ...) — schema để extra="allow" nên raw
# giữ nguyên, Silver dùng được luôn mà không phải join thêm.


def gen_dim_phong_ban(rng: random.Random, **_) -> list[dict]:
    """10 khoa lâm sàng trong DEPTS + các phòng cận lâm sàng / hậu cần."""
    rows = []
    for i, d in enumerate(DEPTS, start=1):
        rows.append({
            "ma_phong_ban": f"PB{i:03d}",
            "ten_phong_ban": d["name"],
            "loai_phong_ban": "lam_sang",
            "so_giuong": d["beds"],
        })
    for j, (ten, loai) in enumerate(PHONG_BAN_HO_TRO, start=len(DEPTS) + 1):
        rows.append({
            "ma_phong_ban": f"PB{j:03d}",
            "ten_phong_ban": ten,
            "loai_phong_ban": loai,
            "so_giuong": 0,
        })
    return rows


def gen_dim_nhan_vien(rng: random.Random, n_staff: int = 200, **_) -> list[dict]:
    """Bắt đầu bằng 8 người thật trong STAFF, sinh thêm cho đủ n_staff."""
    depts = [d["name"] for d in DEPTS] + [t for t, _ in PHONG_BAN_HO_TRO]
    rows = []

    for i, s in enumerate(STAFF, start=1):
        # STAFF lưu tên kèm tiền tố chức danh ("BS. Nguyễn Thị Hà") — bỏ tiền tố,
        # vai trò đã nằm ở cột riêng rồi.
        ten = s["name"].split(". ", 1)[-1]
        rows.append({
            "ma_nhan_vien": f"NV{i:04d}",
            "ten_nhan_vien": ten,
            "vai_tro": s["title"],
            "khoa": s["dept"],
        })

    for i in range(len(STAFF) + 1, n_staff + 1):
        ten, gioi_tinh = _ho_ten(rng)
        rows.append({
            "ma_nhan_vien": f"NV{i:04d}",
            "ten_nhan_vien": ten,
            "vai_tro": rng.choice(VAI_TRO),
            "khoa": rng.choice(depts),
            "gioi_tinh": gioi_tinh,
        })
    return rows


def gen_dim_benh_nhan(rng: random.Random, n_patients: int = 1000,
                      id_offset: int = 0, **_) -> list[dict]:
    """Mã bệnh nhân theo format BN26xxxxxx giống INPATIENTS trong shared/data.py.

    `id_offset` bỏ qua N mã đầu — dùng khi phải bắn tiếp một lô dở dang mà không
    muốn ghi đè phần đã vào raw (raw là append-only, gửi lại là nhân đôi).

    Phần bị bỏ qua VẪN phải rút số ngẫu nhiên rồi vứt đi, để tên gắn với mã là
    hàm thuần của (seed, i) — không phụ thuộc lô. Nhảy thẳng tới `id_offset+1`
    thì lô sau bắt đầu lại từ đầu dãy random và lặp y nguyên tên của lô đầu
    (BN26000001 và BN26100001 cùng tên), làm hỏng luôn khả năng đối chiếu.
    """
    today = date.today()
    rows = []
    for i in range(1, n_patients + 1):
        ten, gioi_tinh = _ho_ten(rng)
        # Phân bố tuổi lệch về người lớn tuổi — sát với cơ cấu bệnh nhân thật.
        tuoi = rng.choices(
            [rng.randint(0, 15), rng.randint(16, 39), rng.randint(40, 64), rng.randint(65, 95)],
            weights=[15, 25, 35, 25],
        )[0]
        ngay_sinh = today - timedelta(days=tuoi * 365 + rng.randint(0, 364))
        dia_chi = f"{rng.choice(QUAN)}, {rng.choice(TINH)}"
        so_dien_thoai = f"0{rng.choice('35789')}{rng.randint(0, 99999999):08d}"
        # Không phải ai cũng có BHYT — để Silver có case null mà xử lý.
        so_bhyt = (f"{rng.choice('DKGH')}{rng.randint(1, 4)}{rng.randint(0, 10**13):013d}"
                   if rng.random() < 0.82 else None)

        # Skip phải nằm SAU toàn bộ lời gọi rng ở trên. Đặt trước, hoặc để rng
        # nằm trong dict literal bên dưới, là dòng bị bỏ qua không rút đủ số —
        # dãy random lệch pha và lô sau ra tên khác hẳn lô liền mạch.
        if i <= id_offset:
            continue

        rows.append({
            "ma_benh_nhan": f"BN26{i:06d}",
            "ten_benh_nhan": ten,
            "gioi_tinh": gioi_tinh,
            "ngay_sinh": ngay_sinh.isoformat(),
            "dia_chi": dia_chi,
            "so_dien_thoai": so_dien_thoai,
            "so_bhyt": so_bhyt,
        })
    return rows


def gen_dim_trang_thai_xn(rng: random.Random, **_) -> list[dict]:
    return [
        {"trang_thai_xn_id": i, "trang_thai_xn_desc": desc}
        for i, desc in enumerate(TRANG_THAI_XN, start=1)
    ]


def gen_dim_tt_thanh_toan(rng: random.Random, **_) -> list[dict]:
    return [
        {"ma_tt_thanh_toan": i, "ma_thanh_toan_decs": desc}
        for i, desc in enumerate(TT_THANH_TOAN, start=1)
    ]


def gen_dim_trang_thai_kham(rng: random.Random, **_) -> list[dict]:
    return [
        {"trang_thai_kham_id": i, "trang_thai_kham_desc": desc}
        for i, desc in enumerate(TRANG_THAI_KHAM, start=1)
    ]


# ── Bảng FACT: lượt khám ─────────────────────────────────────────────────────

# Thứ tự nhân quả của một lượt khám. Mọi KPI của M01 là hiệu giữa hai mốc trong
# danh sách này, nên thứ tự phải đúng tuyệt đối — không được có mốc sau < mốc trước.
TIME_COLS = [
    "time_dang_ky_kham",
    "time_bat_dau_kham",
    "time_chi_dinh_cls",
    "time_lay_mau",
    "time_chay_may_xn",
    "time_tra_ket_qua_xn",
    "time_ra_ylenh",
    "time_thanh_toan",
    "time_xuat_thuoc",
    "time_hoan_thanh",
]

# Giờ đăng ký khám: hai đỉnh sáng (8-10h) và chiều (13-15h), nghỉ trưa lõm xuống.
GIO_DANG_KY = [7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17]
TRONG_SO_GIO = [8, 14, 13, 11, 8, 3, 10, 11, 9, 7, 3]


def _timeline(rng: random.Random, dang_ky, has_cls: bool, has_thuoc: bool,
              cap_cuu: bool) -> dict:
    """Dựng ĐỦ 10 mốc của một lượt khám đã hoàn tất, theo đúng thứ tự nhân quả.

    Chưa quan tâm lượt khám đã đi tới đâu — việc cắt ngắn để bên gọi lo (xem
    `_cat_theo_moc`). Tách làm hai bước như vậy thì timestamp và trạng thái
    không bao giờ mâu thuẫn nhau được, vì trạng thái suy RA TỪ timestamp chứ
    không sinh độc lập rồi ghép lại.
    """
    m = lambda a, b: timedelta(minutes=rng.randint(a, b))  # noqa: E731
    t = {"time_dang_ky_kham": dang_ky}

    # Chờ khám — chính là chỉ số "Chờ khám TB" và "Chờ max" của dashboard.
    if cap_cuu:
        cho = timedelta(minutes=rng.randint(1, 8))         # cấp cứu vào gần như ngay
        #   ^ tối thiểu 1' để time_bat_dau_kham != time_dang_ky_kham (chờ 0' làm
        #     hai mốc trùng nhau → query so_phut_cho > 0 rớt hết, không ra kết quả)
    elif rng.random() < 0.06:
        cho = timedelta(minutes=rng.randint(60, 150))      # đuôi dài → "Chờ max"
    else:
        cho = timedelta(minutes=max(1, int(rng.gauss(22, 12))))
    cur = dang_ky + cho
    t["time_bat_dau_kham"] = cur

    if has_cls:
        cur += m(5, 20);  t["time_chi_dinh_cls"] = cur
        cur += m(3, 25);  t["time_lay_mau"] = cur
        cur += m(5, 40);  t["time_chay_may_xn"] = cur
        cur += m(20, 90); t["time_tra_ket_qua_xn"] = cur

    cur += m(5, 25);  t["time_ra_ylenh"] = cur
    cur += m(3, 30);  t["time_thanh_toan"] = cur
    if has_thuoc:
        cur += m(5, 25); t["time_xuat_thuoc"] = cur
    cur += m(2, 10);  t["time_hoan_thanh"] = cur
    return t


def _cat_theo_moc(t: dict, moc) -> dict:
    """Bỏ các mốc chưa xảy ra tính đến `moc`; đủ 10 cột, cột chưa tới thì null.

    Nhờ bước này mà lượt khám của hôm nay tự động nằm rải rác ở mọi trạng thái
    (đang chờ / đang khám / chờ kết quả XN / xong), còn ngày cũ thì đã hoàn tất
    — không cần luật riêng cho "hôm nay", chỉ cần cắt đúng một chỗ.
    """
    return {c: (v.isoformat(timespec="seconds")
                if (v := t.get(c)) is not None and v <= moc else None)
            for c in TIME_COLS}


def _visit_row(rng: random.Random, dang_ky, bay_gio, pool, phong_kham, ma_cap_cuu,
               n_staff: int, cap_cuu: bool, has_cls: bool, has_thuoc: bool, stt: int) -> dict:
    """Dựng ĐỦ 1 dòng fact cho một lượt đăng ký lúc `dang_ky`, cắt theo `bay_gio`.

    Trạng thái (khám/xét nghiệm/thanh toán/thuốc) SUY RA TỪ timeline chứ không bốc
    random, nên timestamp và trạng thái không bao giờ mâu thuẫn (vd không có dòng
    "Đã khám" mà time_bat_dau_kham null). Dùng chung cho cả lượt trong ngày lẫn cụm
    hàng đợi sống hôm nay.
    """
    times = _cat_theo_moc(_timeline(rng, dang_ky, has_cls, has_thuoc, cap_cuu), bay_gio)
    ma_bn, ten_bn = pool[rng.randrange(len(pool))]

    # Chưa gọi vào khám thì có thể chưa phân công bác sĩ.
    da_kham = times["time_bat_dau_kham"] is not None
    co_bs = da_kham or rng.random() < 0.7
    ma_nv = f"NV{rng.randint(1, n_staff):04d}" if co_bs else None

    if times["time_hoan_thanh"]:
        tt_kham = 3                                       # Đã khám
    elif da_kham:
        tt_kham = 2                                       # Đang khám
    else:
        tt_kham = 1                                       # Đang chờ

    if not has_cls or not times["time_chi_dinh_cls"]:
        tt_xn = 6                                         # Đã đăng ký khám, chưa chỉ định CLS
    elif times["time_tra_ket_qua_xn"] and times["time_ra_ylenh"]:
        tt_xn = 5                                         # Đã duyệt KQ
    elif times["time_tra_ket_qua_xn"]:
        tt_xn = 4                                         # Đã trả kết quả
    elif times["time_chay_may_xn"]:
        tt_xn = 3                                         # Đang xét nghiệm
    elif times["time_lay_mau"]:
        tt_xn = 2                                         # Đã lấy mẫu
    else:
        tt_xn = 1                                         # Chờ xét nghiệm

    if times["time_thanh_toan"]:
        tt_tt = 3                                         # Đã thanh toán
    elif da_kham:
        tt_tt = 2                                         # Đã tạm ứng
    else:
        tt_tt = 1                                         # Chưa tạm ứng

    if not has_thuoc:
        tt_thuoc = "Không kê thuốc"
    elif times["time_xuat_thuoc"]:
        tt_thuoc = "Đã xuất thuốc"
    elif times["time_ra_ylenh"]:
        tt_thuoc = "Chờ xuất thuốc"
    else:
        tt_thuoc = None

    return {
        "so_kham_benh_id": f"SK26{stt:08d}",
        "benh_nhan_ma": ma_bn,
        "benh_nhan_ten": ten_bn,
        "ma_nhan_vien": ma_nv,
        "ma_phong_ban": ma_cap_cuu if cap_cuu else rng.choice(phong_kham),
        "trang_thai_kham_id": tt_kham,
        "trang_thai_xn_id": tt_xn,
        "ma_tt_thanh_toan": tt_tt,
        "trang_thai_ylenh_thuoc": tt_thuoc,
        "is_ca_cap_cuu": cap_cuu,
        "is_phan_cong_KCB": co_bs,
        # Suy từ timeline như các trạng thái khác: chỉ lượt đã HOÀN THÀNH mới kết
        # luận được có nhập viện hay không — đang chờ khám thì chưa ai quyết định.
        # Ca cấp cứu nhập viện nhiều hơn hẳn khám thường.
        "trang_thai_nhap_vien": bool(times["time_hoan_thanh"])
                                and rng.random() < (0.35 if cap_cuu else 0.06),
        **times,
    }


def gen_fact_kham_chua_benh(rng: random.Random, n_patients: int = 1000,
                            n_staff: int = 200, days: int = 30,
                            visits_per_day: int = 1200, seed: int = 42,
                            patient_pool: list | None = None, **_) -> list[dict]:
    """Mỗi dòng = 1 lượt khám, trải trên `days` ngày gần nhất.

    Khoá ngoại trỏ đúng vào 6 bảng dim đã gửi trước đó. `benh_nhan_ten` là cột
    phi chuẩn hoá nên phải KHỚP với `dim_benh_nhan` bên nhận, không thì cùng một
    mã lại ra hai tên.

    Mặc định dựng lại danh sách ấy bằng `Random(seed)` mới tinh — cùng seed +
    cùng `--patients` ⇒ cùng bộ tên, với điều kiện dim được đẩy MỘT LẦN LIỀN
    MẠCH. Nếu dim đã đẩy làm nhiều lô bằng `--id-offset` của bản cũ (bản đó
    không tua random nên lô sau lặp tên lô đầu) thì không tái tạo được: khi ấy
    truyền `patient_pool` — danh sách [[mã, tên]] lấy thẳng từ bên nhận.
    """
    pool = ([(x[0], x[1]) for x in patient_pool] if patient_pool else
            [(r["ma_benh_nhan"], r["ten_benh_nhan"])
             for r in gen_dim_benh_nhan(random.Random(seed), n_patients=n_patients)])
    phong_kham = [r["ma_phong_ban"] for r in gen_dim_phong_ban(rng)
                  if r["loai_phong_ban"] == "lam_sang"]
    ma_cap_cuu = "PB020"          # phòng Cấp cứu trong dim_phong_ban

    bay_gio = datetime.now()
    hom_nay = bay_gio.date()
    rows, stt = [], 0

    for lui in range(days - 1, -1, -1):
        ngay = hom_nay - timedelta(days=lui)
        # Cuối tuần vắng hơn hẳn; thêm nhiễu ±15% cho khỏi phẳng lì.
        so_luot = visits_per_day * (0.45 if ngay.weekday() >= 5 else 1.0)
        so_luot = int(so_luot * rng.uniform(0.85, 1.15))

        for _ in range(so_luot):
            cap_cuu = rng.random() < 0.05
            has_cls = rng.random() < 0.58
            has_thuoc = rng.random() < 0.72

            gio = rng.randint(0, 23) if cap_cuu else rng.choices(GIO_DANG_KY, TRONG_SO_GIO)[0]
            dang_ky = datetime(ngay.year, ngay.month, ngay.day,
                               gio, rng.randint(0, 59), rng.randint(0, 59))
            # Lượt khám của giờ chưa tới thì chưa tồn tại. Bỏ qua thay vì cắt,
            # vì cắt sẽ để lại dòng có time_dang_ky_kham null — vô nghĩa, và sai
            # spec (mốc đăng ký là bắt buộc). Hệ quả: ngày hôm nay là ngày dở,
            # số lượt ít hơn ngày đủ — đúng như dữ liệu thật lúc đang chạy.
            if dang_ky > bay_gio:
                continue

            stt += 1
            rows.append(_visit_row(rng, dang_ky, bay_gio, pool, phong_kham,
                                   ma_cap_cuu, n_staff, cap_cuu, has_cls, has_thuoc, stt))

    # ── HÀNG ĐỢI SỐNG cho HÔM NAY ────────────────────────────────────────────
    # Vòng lặp trên sinh lượt theo GIỜ HÀNH CHÍNH (7-17h) rồi cắt ở bay_gio; nếu
    # chạy mock ngoài khung đó (tối/sáng sớm) thì hôm nay không còn ai "Đang chờ" /
    # "Đang khám" → card "Chờ tối đa" = 0 và drawer /waiting-patients rỗng dù card
    # "Chờ khám TB" vẫn có số. Bơm thêm một cụm lượt ĐĂNG KÝ TRONG ~80' GẦN NHẤT
    # trước bay_gio để LUÔN có hàng đợi thật tại thời điểm xem: người vừa đăng ký
    # (Đang chờ), người vừa gọi vào (Đang khám), vài người vừa xong (Đã khám) —
    # trạng thái vẫn tự SUY RA từ timeline nên không mâu thuẫn. Số nhỏ, không lệch tổng.
    n_live = max(15, visits_per_day // 30)
    for _ in range(n_live):
        cap_cuu = rng.random() < 0.05
        has_cls = rng.random() < 0.58
        has_thuoc = rng.random() < 0.72
        dang_ky = bay_gio - timedelta(minutes=rng.randint(0, 80), seconds=rng.randint(0, 59))
        stt += 1
        rows.append(_visit_row(rng, dang_ky, bay_gio, pool, phong_kham,
                               ma_cap_cuu, n_staff, cap_cuu, has_cls, has_thuoc, stt))
    return rows


GENERATORS = {
    "dim_phong_ban": gen_dim_phong_ban,
    "dim_benh_nhan": gen_dim_benh_nhan,
    "dim_nhan_vien": gen_dim_nhan_vien,
    "dim_trang_thai_xn": gen_dim_trang_thai_xn,
    "dim_tt_thanh_toan": gen_dim_tt_thanh_toan,
    "dim_trang_thai_kham": gen_dim_trang_thai_kham,
    # Fact đi SAU cùng: khoá ngoại của nó trỏ vào các dim ở trên.
    "fact_kham_chua_benh": gen_fact_kham_chua_benh,
}


# ── Gọi API ──────────────────────────────────────────────────────────────────


def post_batch(base_url: str, table: str, rows: list[dict], api_key: str | None,
               source: str, timeout: int = 60) -> dict:
    """POST một lô sang endpoint ingest. Ném RuntimeError kèm body lỗi nếu fail."""
    url = f"{base_url.rstrip('/')}/api/v1/ingest/{table}"
    body = json.dumps({"rows": rows, "source": source}, ensure_ascii=False).encode("utf-8")

    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Content-Type", "application/json")
    if api_key:
        req.add_header("X-API-Key", api_key)

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        # 422 trả về chi tiết dòng nào sai — in ra mới sửa được generator.
        raise RuntimeError(f"HTTP {e.code} từ {url}: {e.read().decode('utf-8', 'replace')[:2000]}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"Không kết nối được {url}: {e.reason}") from e
    except TimeoutError as e:
        # Ghi S3 chậm thì socket timeout ném thẳng TimeoutError, không bọc trong
        # URLError — không bắt ở đây là cả script chết giữa chừng.
        raise RuntimeError(f"Timeout sau {timeout}s khi POST {url}") from e


def chunked(rows: list[dict], size: int):
    for i in range(0, len(rows), size):
        yield rows[i:i + size]


def main() -> int:
    p = argparse.ArgumentParser(
        description="Sinh mock data 6 bảng dimension + 1 bảng fact, bắn vào API ingest của HDOS.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("--base-url", default="http://192.168.100.60:8000",
                   help="Gốc API (mặc định: %(default)s)")
    p.add_argument("--tables", default="all",
                   help=f"Danh sách bảng cách nhau bằng dấu phẩy, hoặc 'all'. Hợp lệ: {', '.join(GENERATORS)}")
    p.add_argument("--patients", type=int, default=1000, help="Số bệnh nhân (mặc định: %(default)s)")
    p.add_argument("--staff", type=int, default=200, help="Số nhân viên (mặc định: %(default)s)")
    p.add_argument("--days", type=int, default=30,
                   help="fact: số ngày gần nhất có lượt khám (mặc định: %(default)s)")
    p.add_argument("--visits-per-day", type=int, default=1200,
                   help="fact: lượt khám mỗi ngày thường; cuối tuần tự giảm còn ~45%% (mặc định: %(default)s)")
    p.add_argument("--patient-pool", default=None, metavar="FILE",
                   help="fact: file JSON [[ma_benh_nhan, ten_benh_nhan], ...] lấy từ bên nhận. "
                        "Dùng khi dim_benh_nhan bên đó không tái tạo lại được bằng seed")
    p.add_argument("--id-offset", type=int, default=0,
                   help="Bỏ qua N bệnh nhân đầu — để bắn tiếp lô dở dang, không gửi lại phần đã vào")
    p.add_argument("--batch-size", type=int, default=5000,
                   help="Số dòng mỗi lần POST — dưới INGEST_MAX_ROWS của server (mặc định: %(default)s)")
    p.add_argument("--api-key", default=None, help="Giá trị header X-API-Key nếu server có bật")
    p.add_argument("--source", default="mockdata", help="Nhãn _source ghi kèm vào raw (mặc định: %(default)s)")
    p.add_argument("--timeout", type=int, default=60,
                   help="Timeout mỗi lần POST, giây. Lưu ý client bỏ cuộc KHÔNG huỷ được "
                        "lệnh ghi phía server — lô đó vẫn vào raw (mặc định: %(default)s)")
    p.add_argument("--seed", type=int, default=42, help="Seed random để chạy lại ra cùng dữ liệu")
    p.add_argument("--dry-run", action="store_true",
                   help="Chỉ in 2 dòng mẫu + số lượng, KHÔNG gọi API")
    args = p.parse_args()

    if args.tables == "all":
        tables = list(GENERATORS)
    else:
        tables = [t.strip() for t in args.tables.split(",") if t.strip()]
        unknown = [t for t in tables if t not in GENERATORS]
        if unknown:
            p.error(f"Bảng không hợp lệ: {', '.join(unknown)}. Hợp lệ: {', '.join(GENERATORS)}")

    patient_pool = None
    if args.patient_pool:
        with open(args.patient_pool, encoding="utf-8") as f:
            patient_pool = json.load(f)
        print(f"pool bệnh nhân: {len(patient_pool):,} dòng từ {args.patient_pool}")

    rng = random.Random(args.seed)
    failed = False

    for table in tables:
        rows = GENERATORS[table](rng, n_patients=args.patients, n_staff=args.staff,
                                 id_offset=args.id_offset, days=args.days,
                                 visits_per_day=args.visits_per_day, seed=args.seed,
                                 patient_pool=patient_pool)
        print(f"\n{table}: {len(rows)} dòng")

        if args.dry_run:
            for row in rows[:2]:
                print("   " + json.dumps(row, ensure_ascii=False))
            if len(rows) > 2:
                print(f"   ... còn {len(rows) - 2} dòng")
            continue

        for batch in chunked(rows, args.batch_size):
            try:
                res = post_batch(args.base_url, table, batch, args.api_key, args.source,
                                 timeout=args.timeout)
                print(f"   ✓ {res['rows']} dòng → {res['path']}")
            except RuntimeError as e:
                # Bảng này hỏng thì báo và đi tiếp — không để một bảng chặn cả mẻ.
                print(f"   ✗ {e}", file=sys.stderr)
                failed = True
                break

    if args.dry_run:
        print("\n(dry-run — chưa gọi API)")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
