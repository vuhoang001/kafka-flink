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
from datetime import date, timedelta

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent))

from app.shared.data import DEPTS, STAFF  # noqa: E402

# ── Danh mục trạng thái: tập đóng, bám đúng comment trong schemas.py ──────────

TRANG_THAI_XN = [
    "Chờ xét nghiệm",
    "Đã lấy mẫu",
    "Đang xét nghiệm",
    "Đã trả kết quả",
    "Đã duyệt KQ",
]

TT_THANH_TOAN = ["Chưa tạm ứng", "Đã tạm ứng", "Đã thanh toán"]

TRANG_THAI_KHAM = ["Đang chờ", "Đang khám", "Đã khám"]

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


def gen_dim_benh_nhan(rng: random.Random, n_patients: int = 1000, **_) -> list[dict]:
    """Mã bệnh nhân theo format BN26xxxxxx giống INPATIENTS trong shared/data.py."""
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
        rows.append({
            "ma_benh_nhan": f"BN26{i:06d}",
            "ten_benh_nhan": ten,
            "gioi_tinh": gioi_tinh,
            "ngay_sinh": ngay_sinh.isoformat(),
            "dia_chi": f"{rng.choice(QUAN)}, {rng.choice(TINH)}",
            "so_dien_thoai": f"0{rng.choice('35789')}{rng.randint(0, 99999999):08d}",
            # Không phải ai cũng có BHYT — để Silver có case null mà xử lý.
            "so_bhyt": (
                f"{rng.choice('DKGH')}{rng.randint(1, 4)}{rng.randint(0, 10**13):013d}"
                if rng.random() < 0.82 else None
            ),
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


GENERATORS = {
    "dim_phong_ban": gen_dim_phong_ban,
    "dim_benh_nhan": gen_dim_benh_nhan,
    "dim_nhan_vien": gen_dim_nhan_vien,
    "dim_trang_thai_xn": gen_dim_trang_thai_xn,
    "dim_tt_thanh_toan": gen_dim_tt_thanh_toan,
    "dim_trang_thai_kham": gen_dim_trang_thai_kham,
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


def chunked(rows: list[dict], size: int):
    for i in range(0, len(rows), size):
        yield rows[i:i + size]


def main() -> int:
    p = argparse.ArgumentParser(
        description="Sinh mock data 6 bảng dimension và bắn vào API ingest của HDOS.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("--base-url", default="http://192.168.100.60:8000",
                   help="Gốc API (mặc định: %(default)s)")
    p.add_argument("--tables", default="all",
                   help=f"Danh sách bảng cách nhau bằng dấu phẩy, hoặc 'all'. Hợp lệ: {', '.join(GENERATORS)}")
    p.add_argument("--patients", type=int, default=1000, help="Số bệnh nhân (mặc định: %(default)s)")
    p.add_argument("--staff", type=int, default=200, help="Số nhân viên (mặc định: %(default)s)")
    p.add_argument("--batch-size", type=int, default=5000,
                   help="Số dòng mỗi lần POST — dưới INGEST_MAX_ROWS của server (mặc định: %(default)s)")
    p.add_argument("--api-key", default=None, help="Giá trị header X-API-Key nếu server có bật")
    p.add_argument("--source", default="mockdata", help="Nhãn _source ghi kèm vào raw (mặc định: %(default)s)")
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

    rng = random.Random(args.seed)
    failed = False

    for table in tables:
        rows = GENERATORS[table](rng, n_patients=args.patients, n_staff=args.staff)
        print(f"\n{table}: {len(rows)} dòng")

        if args.dry_run:
            for row in rows[:2]:
                print("   " + json.dumps(row, ensure_ascii=False))
            if len(rows) > 2:
                print(f"   ... còn {len(rows) - 2} dòng")
            continue

        for batch in chunked(rows, args.batch_size):
            try:
                res = post_batch(args.base_url, table, batch, args.api_key, args.source)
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
