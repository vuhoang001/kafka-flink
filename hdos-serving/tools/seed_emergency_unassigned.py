#!/usr/bin/env python3
"""Seed CA CẤP CỨU CHƯA PHÂN CÔNG bác sĩ để card /emergency-unassigned có dữ liệu.

Sinh các lượt fact_kham_chua_benh ĐÚNG LOGIC nghiệp vụ của ca chưa phân công:
    is_ca_cap_cuu    = True
    is_phan_cong_KCB = False        (chưa phân công)
    ma_nhan_vien     = None         (chưa có bác sĩ)
    time_bat_dau_kham= None         (CHƯA vào khám — có phân công + có BS mới bắt đầu)
    trang_thai_kham_id = 1          (Đang chờ)
chỉ có mốc `time_dang_ky_kham` ở quá khứ → endpoint tính "chờ tới hiện tại".
Bắn vào API ingest (→ iceberg.hdos_silver.fact_kham_chua_benh).

CHẠY:
    python tools/seed_emergency_unassigned.py                       # mặc định 40 ca, prefix EU
    python tools/seed_emergency_unassigned.py --base-url http://192.168.100.60:8000 --count 60
    python tools/seed_emergency_unassigned.py --dry-run             # xem trước, không gọi API

so_kham_benh_id = "<prefix>-<i>" (mặc định prefix "EU" → EU-0001..). Cùng prefix +
count + seed ⇒ cùng ID ⇒ silver UPSERT theo PK, chạy lại là GHI ĐÈ (không nhân đôi).
Muốn ghi đè một batch cũ có prefix khác: truyền --prefix đúng prefix đó.

Dọn (trên Trino):
    DELETE FROM iceberg.hdos_silver.fact_kham_chua_benh WHERE so_kham_benh_id LIKE 'EU-%';

Chỉ dùng stdlib.
"""

import argparse
import json
import random
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta

_HO = ["Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Vũ", "Đặng", "Bùi", "Đỗ", "Hồ", "Ngô", "Dương", "Lý"]
_DEM = ["Văn", "Thị", "Hữu", "Đức", "Minh", "Quang", "Thanh", "Ngọc", "Gia", "Bá", "Kim", "Diệu"]
_TEN = ["An", "Bình", "Cường", "Dũng", "Hà", "Hoa", "Hùng", "Khánh", "Linh", "Mai",
        "Nam", "Phượng", "Quân", "Sơn", "Trang", "Vinh", "Yến"]

# Phòng cấp cứu + vài khoa lâm sàng (khớp dim_phong_ban PB001..PB025).
_PB = ["PB020", "PB001", "PB002", "PB005", "PB008", "PB012"]

# 9 mốc SAU đăng ký — ca chưa phân công thì tất cả đều NULL (chưa vào khám).
_TIME_COLS = [
    "time_bat_dau_kham", "time_chi_dinh_cls", "time_lay_mau", "time_chay_may_xn",
    "time_tra_ket_qua_xn", "time_ra_ylenh", "time_thanh_toan", "time_xuat_thuoc",
    "time_hoan_thanh",
]


def _iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


def _rand_name(rng: random.Random) -> str:
    return f"{rng.choice(_HO)} {rng.choice(_DEM)} {rng.choice(_TEN)}"


def gen_rows(count: int, seed: int, prefix: str) -> list[dict]:
    rng = random.Random(seed)
    now = datetime.now()
    rows = []
    for i in range(1, count + 1):
        # Đăng ký ở quá khứ (1..180') → "chờ tới hiện tại" ra số phút đã chờ.
        dang_ky = now - timedelta(minutes=rng.randint(1, 180), seconds=rng.randint(0, 59))
        row = {c: None for c in _TIME_COLS}   # mọi mốc sau đăng ký = NULL
        row.update({
            "trang_thai_xn_id": None,
            "ma_tt_thanh_toan": None,
            "trang_thai_ylenh_thuoc": None,
            "so_kham_benh_id": f"{prefix}-{i:04d}",
            "benh_nhan_ma": f"EUBN{i:05d}",
            "benh_nhan_ten": f"{_rand_name(rng)} (cc)",
            "ma_nhan_vien": None,          # chưa phân công → CHƯA có bác sĩ
            "ma_phong_ban": rng.choice(_PB),
            "trang_thai_kham_id": 1,       # Đang chờ (chưa vào khám)
            "is_ca_cap_cuu": True,
            "is_phan_cong_KCB": False,
            "trang_thai_nhap_vien": False,  # chưa khám thì chưa thể có chỉ định nhập viện
            "time_dang_ky_kham": _iso(dang_ky),
        })
        rows.append(row)
    return rows


def post(base_url: str, rows: list[dict], api_key: str | None, timeout: int) -> dict:
    url = f"{base_url.rstrip('/')}/api/v1/ingest/fact_kham_chua_benh"
    body = json.dumps({"rows": rows, "source": "seed-unassigned"}, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Content-Type", "application/json")
    if api_key:
        req.add_header("X-API-Key", api_key)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:800]}") from e


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--base-url", default="http://192.168.100.60:8000")
    p.add_argument("--count", type=int, default=40)
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--prefix", default="EU", help="Tiền tố so_kham_benh_id (đổi để ghi đè batch cũ)")
    p.add_argument("--api-key", default=None)
    p.add_argument("--timeout", type=int, default=60)
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()

    rows = gen_rows(args.count, args.seed, args.prefix)
    print(f"Sinh {len(rows)} ca cấp cứu CHƯA phân công (prefix {args.prefix!r}): "
          f"ma_nhan_vien=null, time_bat_dau_kham=null, trang_thai=Đang chờ")
    if args.dry_run:
        for r in rows[:2]:
            print("  " + json.dumps(r, ensure_ascii=False))
        print(f"  ... còn {max(0, len(rows) - 2)} dòng\n(dry-run — chưa gọi API)")
        return 0
    try:
        res = post(args.base_url, rows, args.api_key, args.timeout)
        print(f"✓ đã bắn {res.get('rows', len(rows))} dòng → {res.get('path', '?')}")
        print(f"  silver: {res.get('silver', {})}")
    except RuntimeError as e:
        print(f"✗ {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
