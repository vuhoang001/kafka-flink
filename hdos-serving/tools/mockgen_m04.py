#!/usr/bin/env python3
"""M04 (Phẫu thuật) mock generator — 50 ca/ngày, NDJSON thẳng vào raw zone.

Modeled on the BE's M01 pattern (kcb_spec.py + seed_kcb_50.py): master pools in one
place, INT keys for *_id columns (chữ chỉ là nhãn — the silent-NULL trap), deterministic
rng, FK codes ONLY (never "code - name" concat). Differences from his flow: we do NOT
POST to the ingest API (it has no M04 schemas) — we write NDJSON files directly in the
exact `storage.py` layout our hdos_dm DAG discovers:

    hdos-raw/<table>/ingest_date=<d>/<table>_<ts>_<batch>.json
    (each row stamped _ingested_at (DISTINCT per record — the _latest tie-break
     orders by it), _batch_id, _source)

Referential integrity: staff/patient/department codes are READ from the landed M01
dim raw (mc cat) so fact FKs point at rows that exist in the lake. The M04-only dims
(phòng mổ, dịch vụ, trạng thái phòng mổ, đvt, date, tai biến, tử vong) are generated here.

Schema = the DA's updated M04 Mart sheet + the one agreed fix: fact carries
`ma_phong_ban` (dept FK — stats-by-department is impossible without it). Timeline
milestones (vào phòng/rạch da/…) deliberately absent — HIS has no data; PM dropped it.
Vật tư (supplies) absent — that's M07 inventory, not the surgery fact.

Usage (on nn; mc alias m66 must exist):
    python3 mockgen_m04.py [--date YYYY-MM-DD] [--cases 50] [--seed 7] [--dry-run]
"""

import argparse
import json
import random
import subprocess
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

MC = "mc"
DEST = "m66/hdos-warehouse/hdos-raw"          # our .66 raw zone (mc alias m66)

# ── M04 master pools (mã nghiệp vụ; *_id numeric = khoá thật, chữ = nhãn) ──────
PHONG_MO = [(f"OR_{i:02d}", f"Phòng mổ {i:02d}") for i in range(1, 9)]   # 8 phòng

DICH_VU = [  # (ma, ten, phút tiêu chuẩn)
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

TAI_BIEN = [(0, "Không"), (1, "Tai biến do phẫu thuật"),
            (2, "Tai biến do gây mê"), (3, "Tai biến do thủ thuật")]
TU_VONG = [(0, "Không"), (1, "Tử vong trên bàn mổ"), (2, "Tử vong sau 24 giờ")]

PP_PHAU_THUAT = ["Mổ mở", "Mổ nội soi", "Mổ nội soi + yêu cầu"]
PP_VO_CAM = ["Gây mê nội khí quản", "Gây tê tại chỗ", "Gây tê tủy sống", "Tiền mê"]

THU = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật"]


def read_landed_dim(table: str, key: str, extra: str | None = None) -> list:
    """Codes (+optional 2nd col) from the landed M01 dim raw — FK phải trỏ vào hàng có thật."""
    out = subprocess.run(
        f"{MC} find {DEST}/{table}/ --name '*.json' --exec '{MC} cat {{}}'",
        shell=True, capture_output=True, text=True, timeout=60).stdout
    rows, seen = [], set()
    for line in out.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        k = r.get(key)
        if k is None or k in seen:
            continue
        seen.add(k)
        rows.append((k, r.get(extra)) if extra else k)
    return rows


def build(day: str, n_cases: int, seed: int) -> dict[str, list[dict]]:
    rng = random.Random(seed * 100003 + int(day.replace("-", "")))
    staff = read_landed_dim("dim_nhan_vien", "ma_nhan_vien", "vai_tro")
    patients = read_landed_dim("dim_benh_nhan", "ma_benh_nhan", "ten_benh_nhan")
    depts = read_landed_dim("dim_phong_ban", "ma_phong_ban")
    if not (staff and patients and depts):
        sys.exit("FATAL: landed M01 dims not readable (dim_nhan_vien/dim_benh_nhan/dim_phong_ban) — FK pools empty")

    doctors = [m for m, r in staff if r and "Bác sĩ" in r] or [m for m, _ in staff]
    nurses = [m for m, r in staff if r and "iều dưỡng" in r] or [m for m, _ in staff]
    others = [m for m, _ in staff]

    y, mo, d_ = (int(x) for x in day.split("-"))
    base = datetime(y, mo, d_, 7, 0)

    facts = []
    active_rooms: dict[str, int] = {}
    for i in range(1, n_cases + 1):
        ma_dv, ten_dv, std = DICH_VU[rng.randrange(len(DICH_VU))]
        start = base + timedelta(minutes=rng.randint(0, 600))
        dur = max(15, int(std * rng.uniform(0.7, 1.4)))
        ongoing = rng.random() < 0.12                       # ~6 ca đang mổ
        room = PHONG_MO[rng.randrange(len(PHONG_MO))][0]
        if ongoing:
            active_rooms[room] = active_rooms.get(room, 0) + 1
        tb = rng.choice([1, 2, 3]) if rng.random() < 0.05 else 0   # ~5% tai biến (UI chuẩn <3%, mock 4.89%)
        tv = (rng.choice([1, 2]) if rng.random() < 0.3 else 0) if tb else 0  # tử vong hiếm, chỉ khi có tai biến
        bn_ma, bn_ten = patients[rng.randrange(len(patients))]
        facts.append({
            "ca_phau_thuat_id": f"PT{day.replace('-', '')}-{i:03d}",
            "benh_nhan_ma": bn_ma,
            "benh_nhan_ten": bn_ten,
            "ma_phong_ban": rng.choice(depts),
            "ma_phong_mo": room,
            "ma_dich_vu": ma_dv,
            "ten_dich_vu": ten_dv,
            "phuong_phap_pttt": rng.choice(PP_PHAU_THUAT),
            "phuong_phap_vo_cam": rng.choice(PP_VO_CAM),
            "time_bat_dau_phau_thuat": start.isoformat(timespec="seconds"),
            "time_ket_thuc_phau_thuat": None if ongoing else (start + timedelta(minutes=dur)).isoformat(timespec="seconds"),
            "time_tieu_chuan_phau_thuat": std,
            "ma_trang_thai_phong_mo": TT_DANG_MO if ongoing else TT_SAN_SANG,
            "bac_si_pt": rng.choice(doctors),
            "phu_mo_1": rng.choice(others),
            "phu_mo_2": rng.choice(others) if rng.random() < 0.6 else None,
            "bac_si_gay_me": rng.choice(doctors),
            "phu_me_1": rng.choice(others),
            "phu_me_2": rng.choice(others) if rng.random() < 0.3 else None,
            "dieu_duong": rng.choice(nurses),
            "ma_tt_tai_bien": tb,
            "ma_tinh_trang_tv": tv,
            "ngay_key": int(day.replace("-", "")),
        })

    dt = datetime(y, mo, d_)
    dim_date = []
    for dd in range(1, 32):
        try:
            cur = dt.replace(day=dd)
        except ValueError:
            break
        dim_date.append({
            "ngay_key": int(cur.strftime("%Y%m%d")),
            "ngay_day_du": cur.strftime("%Y-%m-%d"),
            "ngay": cur.day, "thang": cur.month,
            "quy": (cur.month - 1) // 3 + 1, "nam": cur.year,
            "thu_trong_tuan": THU[cur.weekday()],
            "is_cuoi_tuan": 1 if cur.weekday() >= 5 else 0,
            "is_ngay_le": 0,
        })

    return {
        "dim_phong_mo": [{"ma_phong_mo": m, "ten_phong_mo": t} for m, t in PHONG_MO],
        "dim_dich_vu": [{"ma_dv_phau_thuat": m, "ten_dv_phau_thuat": t,
                         "time_tieu_chuan_phau_thuat": s} for m, t, s in DICH_VU],
        "dim_trang_thai_phong_mo": [{"ma_trang_thai_phong_mo": i, "ten_trang_thai_phong_mo": t}
                                    for i, t in TRANG_THAI_PHONG_MO],
        "dim_dvt": [{"dvt_ma": m, "dvt_ten": t} for m, t in DVT],
        "dim_date": dim_date,
        "dim_tai_bien": [{"ma_tt_tai_bien": i, "mo_ta_tt_tai_bien": t} for i, t in TAI_BIEN],
        "dim_tu_vong": [{"ma_tinh_trang_tv": i, "mo_ta_tinh_trang_tv": t} for i, t in TU_VONG],
        "fact_phau_thuat": facts,
    }


def land(tables: dict[str, list[dict]], day: str, dry: bool) -> None:
    """NDJSON per table in storage.py's exact layout; _ingested_at distinct per record."""
    ts = datetime.now(timezone.utc)
    stage = Path("/tmp/m04_raw")
    for table, rows in tables.items():
        batch = uuid.uuid4().hex[:8]
        lines = []
        for j, r in enumerate(rows):
            # distinct per record — the _latest tie-break orders by BE's _ingested_at
            lines.append(json.dumps({**r,
                "_ingested_at": (ts + timedelta(milliseconds=j)).isoformat(),
                "_batch_id": batch, "_source": "mockgen_m04"}, ensure_ascii=False))
        rel = f"{table}/ingest_date={day}/{table}_{ts.strftime('%Y%m%dT%H%M%S')}_{batch}.json"
        f = stage / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"{table}: {len(rows)} rows -> {rel}")
        if not dry:
            subprocess.run(f"{MC} cp '{f}' '{DEST}/{rel}'", shell=True, check=True, timeout=60)
    print("LANDED" if not dry else "DRY-RUN (files staged in /tmp/m04_raw, not uploaded)")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=datetime.now().strftime("%Y-%m-%d"))
    ap.add_argument("--cases", type=int, default=50)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    tables = build(a.date, a.cases, a.seed)
    n_tb = sum(1 for r in tables["fact_phau_thuat"] if r["ma_tt_tai_bien"] != 0)
    n_tv = sum(1 for r in tables["fact_phau_thuat"] if r["ma_tinh_trang_tv"] != 0)
    n_on = sum(1 for r in tables["fact_phau_thuat"] if r["time_ket_thuc_phau_thuat"] is None)
    print(f"fact: {len(tables['fact_phau_thuat'])} ca · đang mổ {n_on} · tai biến {n_tb} · tử vong {n_tv}")
    land(tables, a.date, a.dry_run)
    return 0


if __name__ == "__main__":
    sys.exit(main())
