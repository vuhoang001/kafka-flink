#!/usr/bin/env python3
"""Sinh mock data NỘI TRÚ & GIƯỜNG BỆNH (M02) rồi bắn vào API ingest.

Sinh 4 dim + 3 fact KHỚP FK với nhau, gửi đúng thứ tự (dim trước, fact sau):

    dim_loai_su_kien_giuong · dim_trang_thai_dt · dim_giuong_benh · dim_date
    fact_dieu_tri · fact_giuong_thay_doi · fact_giuong_hang_ngay_snapshot

Mô hình: mỗi lượt điều trị (fact_dieu_tri, grain = 1 lần nằm viện) gồm 1-2 CHẶNG
nằm giường (fact_giuong_thay_doi: Gán → có thể Đổi → Giải phóng). Snapshot hằng
ngày (fact_giuong_hang_ngay_snapshot: 1 giường × 1 ngày) SUY RA từ các chặng nằm
→ số liệu công suất giường nhất quán.

FK tham chiếu các dim đã có: ma_benh_nhan = BN26xxxxxx (dim_benh_nhan),
ma_phong_ban = PB0xx (dim_phong_ban), ma_bac_si_dt = NVxxxx (dim_nhan_vien).
Chạy mockdata.py trước để có sẵn các dim đó thì join mới đủ.

CHẠY:
    python tools/mockdata_noitru.py --dry-run
    python tools/mockdata_noitru.py --base-url http://192.168.100.60:8000
    python tools/mockdata_noitru.py --beds 80 --days 60 --admissions 400

PK sinh XÁC ĐỊNH theo seed/chỉ số ⇒ chạy lại = upsert ĐÈ (không nhân đôi). Dọn:
    DELETE FROM iceberg.hdos_silver.fact_dieu_tri WHERE luot_dieu_tri_id >= 900000;
    (tương tự fact_giuong_thay_doi >= 770000, fact_giuong_hang_ngay_snapshot >= 5500000)

Chỉ dùng stdlib.
"""

import argparse
import json
import random
import sys
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta

# ── Hằng ──────────────────────────────────────────────────────────────────────
LOAI_GIUONG = ["Thường", "Dịch vụ", "Hồi sức"]
_THU = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật"]
# (thang, ngay) một số ngày lễ cố định để gắn cờ is_ngay_le.
_NGAY_LE = {(1, 1), (4, 30), (5, 1), (9, 2)}

# Mã PK khởi điểm (deterministic → upsert đè khi chạy lại).
LUOT_BASE = 900000
EVENT_BASE = 770000
SNAP_BASE = 5500000


def _iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


# ── Dimensions ────────────────────────────────────────────────────────────────
def gen_dim_loai_su_kien_giuong() -> list[dict]:
    return [
        {"loai_su_kien_giuong_id": 1, "ten_loai_su_kien_giuong": "Gán giường"},
        {"loai_su_kien_giuong_id": 2, "ten_loai_su_kien_giuong": "Đổi giường"},
        {"loai_su_kien_giuong_id": 3, "ten_loai_su_kien_giuong": "Giải phóng"},
    ]


def gen_dim_trang_thai_dt() -> list[dict]:
    # trang_thai ở fact là FK int sang dim này: 0 = Xuất viện, 1 = Đang điều trị,
    # 2 = Nguy kịch. Đã ra viện chỉ có thể là Xuất viện; còn nằm mới chia 1/2.
    return [
        {"trang_thai_dt_id": 0, "ten_trang_thai_dt": "Xuất viện"},
        {"trang_thai_dt_id": 1, "ten_trang_thai_dt": "Đang điều trị"},
        {"trang_thai_dt_id": 2, "ten_trang_thai_dt": "Nguy kịch"},
    ]


def gen_dim_giuong_benh(rng: random.Random, n_beds: int, dang_nam: set[str]) -> list[dict]:
    """n_beds giường, gom 4 giường / buồng, loại giường ngẫu nhiên.

    `dang_nam` = tập giường đang có người nằm (suy từ `adms`), để `is_su_dung`
    KHỚP với fact chứ không random độc lập — nếu không, dim bảo giường trống mà
    fact_dieu_tri lại còn một lượt chưa ra viện nằm ở đó.
    """
    rows = []
    for i in range(1, n_beds + 1):
        ma = f"G{i:03d}"
        buong = (i - 1) // 4 + 201        # P201, P202, ...
        rows.append({
            "ma_giuong_benh": ma,
            "ma_buong": f"P{buong}",
            "loai_giuong": rng.choices(LOAI_GIUONG, weights=[70, 20, 10])[0],
            "is_su_dung": 1 if ma in dang_nam else 0,
        })
    return rows


def gen_dim_date(days: int) -> list[dict]:
    today = date.today()
    rows = []
    for lui in range(days - 1, -1, -1):
        d = today - timedelta(days=lui)
        rows.append({
            "ngay_key": int(d.strftime("%Y%m%d")),
            "ngay_day_du": d.isoformat(),
            "ngay": d.day, "thang": d.month, "quy": (d.month - 1) // 3 + 1, "nam": d.year,
            "thu_trong_tuan": _THU[d.weekday()],
            "is_cuoi_tuan": 1 if d.weekday() >= 5 else 0,
            "is_ngay_le": 1 if (d.month, d.day) in _NGAY_LE else 0,
        })
    return rows


# ── Fact: lượt điều trị + chặng nằm giường (dựng chung để nhất quán) ──────────
def _plan_admissions(rng, n_adm, n_beds, n_patients, wards, n_staff):
    """Trả list bản ghi lượt điều trị, mỗi cái kèm các CHẶNG nằm giường."""
    now = datetime.now()
    beds = [f"G{i:03d}" for i in range(1, n_beds + 1)]
    adms = []
    for k in range(n_adm):
        admit = now - timedelta(days=rng.randint(0, 55),
                                hours=rng.randint(0, 23), minutes=rng.randint(0, 59))
        los = max(1, int(rng.gauss(6, 4)))          # số ngày nằm ~ N(6,4)
        # ~18% còn đang nằm (chưa ra viện) — ưu tiên các ca mới nhập gần đây.
        dang_nam = rng.random() < 0.18 and (now - admit).days <= 12
        ra_vien = None if dang_nam else admit + timedelta(days=los, hours=rng.randint(0, 12))
        # Ngày ra viện KHÔNG được ở tương lai → coi như vẫn đang nằm.
        if ra_vien is not None and ra_vien > now:
            ra_vien, dang_nam = None, True
        end = ra_vien or now

        # 1-2 chặng: có ~25% đổi giường giữa chừng.
        segs = []
        if rng.random() < 0.25 and (end - admit) > timedelta(days=1):
            doi_luc = admit + (end - admit) * rng.uniform(0.3, 0.7)
            segs.append({"bed": rng.choice(beds), "start": admit, "end": doi_luc, "loai": 1,
                         "reason": "Chuyển buồng"})
            segs.append({"bed": rng.choice(beds), "start": doi_luc, "end": ra_vien, "loai": 2,
                         "reason": rng.choice(["Chuyển khoa Hồi sức", "Nâng hạng giường", "Yêu cầu BN"])})
        else:
            segs.append({"bed": rng.choice(beds), "start": admit, "end": ra_vien, "loai": 1,
                         "reason": None})

        adms.append({
            "luot_id": LUOT_BASE + k + 1,
            "ma_bn": f"BN26{rng.randint(1, n_patients):06d}",
            "ma_pb": rng.choice(wards),
            "ma_bs": f"NV{rng.randint(1, n_staff):04d}",
            "admit": admit, "ra_vien": ra_vien, "dang_nam": dang_nam,
            "los_days": round((end - admit).total_seconds() / 86400, 2),
            "segs": segs,
        })
    return adms


def gen_fact_dieu_tri(adms: list[dict]) -> list[dict]:
    rows = []
    for a in adms:
        # giường hiện tại = giường của chặng cuối
        rows.append({
            "luot_dieu_tri_id": a["luot_id"],
            "ma_benh_nhan": a["ma_bn"],
            "ma_phong_ban": a["ma_pb"],
            "ma_bac_si_dt": a["ma_bs"],
            "ma_giuong_benh": a["segs"][-1]["bed"],
            "time_nhap_vien_dt": _iso(a["admit"]),
            # Đã ra viện -> Xuất viện (0). Còn nằm: ~1/3 (id % 3 == 0) Nguy kịch (2),
            # còn lại Đang điều trị (1).
            "trang_thai": 0 if not a["dang_nam"] else (2 if a["luot_id"] % 3 == 0 else 1),
            "time_ra_vien": None if a["ra_vien"] is None else _iso(a["ra_vien"]),
            "so_ngay_dt": a["los_days"],
        })
    return rows


def gen_fact_giuong_thay_doi(adms: list[dict]) -> list[dict]:
    rows = []
    eid = EVENT_BASE
    for a in adms:
        for seg in a["segs"]:
            eid += 1
            end = seg["end"]
            so_ngay = None if end is None else round((end - seg["start"]).total_seconds() / 86400, 2)
            rows.append({
                "thay_doi_giuong_id": eid,
                "luot_dieu_tri_id": a["luot_id"],
                "ma_benh_nhan": a["ma_bn"],
                "loai_su_kien_giuong_id": seg["loai"],
                "ma_phong_ban": a["ma_pb"],
                "ma_giuong_benh": seg["bed"],
                "time_bat_dau_nam": _iso(seg["start"]),
                "time_ket_thuc_nam": None if end is None else _iso(end),
                "so_ngay_dt": so_ngay,
                "reason": seg["reason"],
            })
        # Sự kiện Giải phóng (loai 3) khi đã ra viện.
        if a["ra_vien"] is not None:
            eid += 1
            rows.append({
                "thay_doi_giuong_id": eid,
                "luot_dieu_tri_id": a["luot_id"],
                "ma_benh_nhan": a["ma_bn"],
                "loai_su_kien_giuong_id": 3,
                "ma_phong_ban": a["ma_pb"],
                "ma_giuong_benh": a["segs"][-1]["bed"],
                "time_bat_dau_nam": _iso(a["ra_vien"]),
                "time_ket_thuc_nam": _iso(a["ra_vien"]),
                "so_ngay_dt": 0,
                "reason": "Ra viện",
            })
    return rows


def gen_snapshot(adms: list[dict], n_beds: int, days: int, bed_ward: dict) -> list[dict]:
    """Ảnh chụp 1 giường × 1 ngày, SUY RA từ các chặng nằm (công suất nhất quán).

    ma_phong_ban = khoa vật lý của GIƯỜNG (bed_ward), luôn có kể cả giường trống.
    """
    now = datetime.now()
    today = now.date()
    day_list = [today - timedelta(days=lui) for lui in range(days - 1, -1, -1)]
    day_set = set(day_list)

    # occ[(bed, day)] = (ma_bn, luot_id, so_gio)
    occ: dict = {}
    for a in adms:
        for seg in a["segs"]:
            start = seg["start"]
            end = seg["end"] or now
            d = start.date()
            while d <= end.date():
                if d in day_set:
                    if d == start.date():
                        gio = round(24 - start.hour - start.minute / 60, 2)
                    elif d == end.date():
                        gio = round(end.hour + end.minute / 60, 2)
                    else:
                        gio = 24.0
                    occ[(seg["bed"], d)] = (a["ma_bn"], a["luot_id"], max(0.0, min(24.0, gio)))
                d += timedelta(days=1)

    rows = []
    sk = SNAP_BASE
    for d in day_list:
        for i in range(1, n_beds + 1):
            sk += 1
            bed = f"G{i:03d}"
            hit = occ.get((bed, d))
            rows.append({
                "snapshot_key": sk,
                "ngay_key": int(d.strftime("%Y%m%d")),
                "ma_giuong_benh_key": bed,
                "ma_phong_ban": bed_ward.get(bed),   # khoa vật lý của giường
                "da_su_dung_flag": 1 if hit else 0,
                "ma_benh_nhan_key": hit[0] if hit else None,
                "luot_dieu_tri_id": hit[1] if hit else None,
                "so_gio_su_dung": hit[2] if hit else 0.0,
            })
    return rows


# ── Gọi API ───────────────────────────────────────────────────────────────────
def post_batch(base_url, table, rows, api_key, timeout):
    url = f"{base_url.rstrip('/')}/api/v1/ingest/{table}"
    body = json.dumps({"rows": rows, "source": "mockdata-noitru"}, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Content-Type", "application/json")
    if api_key:
        req.add_header("X-API-Key", api_key)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code} từ {url}: {e.read().decode('utf-8', 'replace')[:1500]}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"Không kết nối được {url}: {e.reason}") from e


def chunked(rows, size):
    for i in range(0, len(rows), size):
        yield rows[i:i + size]


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--base-url", default="http://192.168.100.60:8000")
    p.add_argument("--beds", type=int, default=60, help="Số giường (mặc định 60)")
    p.add_argument("--days", type=int, default=45, help="Số ngày dim_date + snapshot (mặc định 45)")
    p.add_argument("--admissions", type=int, default=300, help="Số lượt điều trị (mặc định 300)")
    p.add_argument("--patients", type=int, default=1000, help="Cỡ pool ma_benh_nhan BN26xxxxxx")
    p.add_argument("--staff", type=int, default=200, help="Cỡ pool NV bác sĩ")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--batch-size", type=int, default=5000)
    p.add_argument("--api-key", default=None)
    p.add_argument("--timeout", type=int, default=60)
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()

    rng = random.Random(args.seed)
    wards = [f"PB{n:03d}" for n in range(1, 14)]   # 13 khoa lâm sàng có giường
    # Mỗi giường thuộc 1 khoa vật lý (round-robin, xác định) — dùng cho snapshot.
    bed_ward = {f"G{i:03d}": wards[(i - 1) % len(wards)] for i in range(1, args.beds + 1)}

    adms = _plan_admissions(rng, args.admissions, args.beds, args.patients, wards, args.staff)
    # Giường của chặng cuối những lượt chưa ra viện = giường đang bị chiếm.
    giuong_dang_nam = {a["segs"][-1]["bed"] for a in adms if a["dang_nam"]}

    # Thứ tự QUAN TRỌNG: dim trước, fact sau (FK).
    tables = [
        ("dim_loai_su_kien_giuong", gen_dim_loai_su_kien_giuong()),
        ("dim_trang_thai_dt", gen_dim_trang_thai_dt()),
        ("dim_giuong_benh", gen_dim_giuong_benh(rng, args.beds, giuong_dang_nam)),
        ("dim_date", gen_dim_date(args.days)),
        ("fact_dieu_tri", gen_fact_dieu_tri(adms)),
        ("fact_giuong_thay_doi", gen_fact_giuong_thay_doi(adms)),
        ("fact_giuong_hang_ngay_snapshot", gen_snapshot(adms, args.beds, args.days, bed_ward)),
    ]

    failed = False
    for table, rows in tables:
        print(f"\n{table}: {len(rows)} dòng")
        if args.dry_run:
            for r in rows[:2]:
                print("   " + json.dumps(r, ensure_ascii=False))
            if len(rows) > 2:
                print(f"   ... còn {len(rows) - 2} dòng")
            continue
        for batch in chunked(rows, args.batch_size):
            try:
                res = post_batch(args.base_url, table, batch, args.api_key, args.timeout)
                print(f"   ✓ {res.get('rows', len(batch))} dòng → silver: {res.get('silver', {}).get('status')}")
            except RuntimeError as e:
                print(f"   ✗ {e}", file=sys.stderr)
                failed = True
                break

    if args.dry_run:
        print("\n(dry-run — chưa gọi API)")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
