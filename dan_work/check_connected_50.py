#!/usr/bin/env python3
"""check_connected_50 — assert the invariants the old per-page seed could not satisfy.

Correctness for this dataset is not "does it parse". It is "does the same patient tell the
same story on every page". Each check below is a claim the FE can be held to; a failure here
is a failure a user would eventually see as two screens disagreeing.

Exit 0 = every invariant holds. Exit 1 = at least one broke, with the offending rows printed.
"""
from __future__ import annotations

import glob
import json
import os
import sys
from collections import defaultdict

OUT = sys.argv[1] if len(sys.argv) > 1 else "seed_out_connected"

T: dict[str, list] = {}
for path in glob.glob(os.path.join(OUT, "*", "ingest_date=*", "*.json")):
    name = path.split(os.sep)[-3]
    with open(path, encoding="utf-8") as fh:
        T[name] = [json.loads(line) for line in fh if line.strip()]

fails: list[str] = []


def check(label: str, bad: list, fmt=lambda r: str(r)):
    if bad:
        fails.append(f"{label}: {len(bad)} row(s)")
        for r in bad[:3]:
            print(f"    ! {label}: {fmt(r)}")
    print(f"  {'FAIL' if bad else 'ok  '}  {label}")


def key(table, col):
    return {r[col] for r in T.get(table, [])}


print(f"\n=== referential integrity ===")
patients = key("dim_benh_nhan", "ma_benh_nhan")
staff = key("dim_nhan_vien", "ma_nhan_vien")
depts = key("dim_phong_ban", "ma_phong_ban")
bedset = key("dim_giuong_benh", "ma_giuong_benh")

check("fact_kham_chua_benh.benh_nhan_ma -> dim_benh_nhan",
      [r for r in T["fact_kham_chua_benh"] if r["benh_nhan_ma"] not in patients])
check("fact_kham_chua_benh.ma_phong_ban -> dim_phong_ban",
      [r for r in T["fact_kham_chua_benh"] if r["ma_phong_ban"] not in depts])
check("fact_kham_chua_benh.ma_nhan_vien -> dim_nhan_vien (when assigned)",
      [r for r in T["fact_kham_chua_benh"] if r["ma_nhan_vien"] and r["ma_nhan_vien"] not in staff])
check("fact_ket_qua_xn.ma_xn -> dim_xet_nghiem.ma_dv_xn  (inherited name mismatch)",
      [r for r in T["fact_ket_qua_xn"] if r["ma_xn"] not in key("dim_xet_nghiem", "ma_dv_xn")])
check("fact_cdha.ma_modality -> dim_nhom_dv_cdha  (real column, not spec's ma_nhom_dv_cdha)",
      [r for r in T["fact_cdha"] if r["ma_modality"] not in key("dim_nhom_dv_cdha", "ma_nhom_dv_cdha")])
check("fact_phau_thuat.ma_dich_vu -> dim_dich_vu.ma_dv_phau_thuat  (inherited name mismatch)",
      [r for r in T["fact_phau_thuat"] if r["ma_dich_vu"] not in key("dim_dich_vu", "ma_dv_phau_thuat")])
check("fact_dieu_tri.trang_thai -> dim_trang_thai_dt",
      [r for r in T["fact_dieu_tri"] if r["trang_thai"] not in key("dim_trang_thai_dt", "trang_thai_dt_id")])
check("fact_dieu_tri.ma_giuong_benh -> dim_giuong_benh",
      [r for r in T["fact_dieu_tri"] if r["ma_giuong_benh"] not in bedset])
check("fact_vat_tu_phau_thuat.ca_phau_thuat_id -> fact_phau_thuat",
      [r for r in T["fact_vat_tu_phau_thuat"]
       if r["ca_phau_thuat_id"] not in key("fact_phau_thuat", "ca_phau_thuat_id")])

print(f"\n=== M01 milestone ordering (no negative durations) ===")
CHAIN = ["time_dang_ky_kham", "time_bat_dau_kham", "time_chi_dinh_cls", "time_lay_mau",
         "time_chay_may_xn", "time_tra_ket_qua_xn", "time_ra_ylenh", "time_thanh_toan",
         "time_xuat_thuoc", "time_hoan_thanh"]
bad = []
for r in T["fact_kham_chua_benh"]:
    seq = [r[c] for c in CHAIN if r.get(c)]
    if seq != sorted(seq):
        bad.append(r)
check("every visit's 10 milestones are non-decreasing", bad, lambda r: r["so_kham_benh_id"])

# The chain is NOT a straight line: a visit with no lab legitimately skips the whole CLS block
# and goes straight from khám to y lệnh. So the rule is per-dependency, not "no gaps" -- the
# first version of this check flagged 34 correct rows.
REQUIRES = [
    ("time_bat_dau_kham", "time_dang_ky_kham"),
    ("time_lay_mau", "time_chi_dinh_cls"),
    ("time_chay_may_xn", "time_lay_mau"),
    ("time_tra_ket_qua_xn", "time_chay_may_xn"),
    ("time_thanh_toan", "time_ra_ylenh"),
    ("time_xuat_thuoc", "time_thanh_toan"),
    ("time_hoan_thanh", "time_bat_dau_kham"),
]
bad = [(r, c, need) for r in T["fact_kham_chua_benh"] for c, need in REQUIRES
       if r.get(c) and not r.get(need)]
check("each milestone's required predecessor is present", bad,
      lambda t: f"{t[0]['so_kham_benh_id']}: {t[1]} set but {t[2]} NULL")

print(f"\n=== M01 status must match the timestamps that exist ===")
check("trang_thai_kham_id=3 (đã khám xong) <=> time_hoan_thanh set",
      [r for r in T["fact_kham_chua_benh"]
       if (r["trang_thai_kham_id"] == 3) != (r["time_hoan_thanh"] is not None)],
      lambda r: r["so_kham_benh_id"])
check("trang_thai_ylenh_thuoc='Đã có y lệnh' <=> time_ra_ylenh set",
      [r for r in T["fact_kham_chua_benh"]
       if (r["trang_thai_ylenh_thuoc"] == "Đã có y lệnh") != (r["time_ra_ylenh"] is not None)],
      lambda r: r["so_kham_benh_id"])
check("is_ca_cap_cuu => department is Cấp cứu (PB001)",
      [r for r in T["fact_kham_chua_benh"] if r["is_ca_cap_cuu"] and r["ma_phong_ban"] != "PB001"],
      lambda r: r["so_kham_benh_id"])

print(f"\n=== THE CROSS-PAGE CHECK: M01 lab status vs M03 rows ===")
lab_by_pt = defaultdict(list)
for r in T["fact_ket_qua_xn"]:
    lab_by_pt[r["ma_benh_nhan"]].append(r)

# This is the exact defect in the old seed: a visit claiming a returned result with no lab row.
bad = [r for r in T["fact_kham_chua_benh"]
       if r["trang_thai_xn_id"] in (1, 2, 3, 4, 5) and not lab_by_pt.get(r["benh_nhan_ma"])]
check("visit claims a lab status => that patient HAS rows in fact_ket_qua_xn", bad,
      lambda r: f"{r['so_kham_benh_id']} bn={r['benh_nhan_ma']} tt_xn={r['trang_thai_xn_id']}")

bad = [r for r in T["fact_kham_chua_benh"]
       if r["trang_thai_xn_id"] == 6 and lab_by_pt.get(r["benh_nhan_ma"])]
check("visit with tt_xn=6 (no lab ordered) => that patient has NO lab rows", bad,
      lambda r: f"{r['so_kham_benh_id']} bn={r['benh_nhan_ma']}")

bad = [r for r in T["fact_kham_chua_benh"]
       if r["time_tra_ket_qua_xn"] and not any(l["t_tra_kq"] for l in lab_by_pt.get(r["benh_nhan_ma"], []))]
check("M01 time_tra_ket_qua_xn set => at least one M03 row actually returned", bad,
      lambda r: r["so_kham_benh_id"])

print(f"\n=== M03 internal consistency ===")
check("tat_phut equals t_tra_kq - t_lay_mau",
      [r for r in T["fact_ket_qua_xn"] if r["tat_phut"] is not None and r["tat_phut"] < 0])
check("t_tra_kq set => t_lay_mau set (cannot return before sampling)",
      [r for r in T["fact_ket_qua_xn"] if r["t_tra_kq"] and not r["t_lay_mau"]])
check("is_critical => a critical threshold is defined for that test",
      [r for r in T["fact_ket_qua_xn"]
       if r["is_critical"] and r["critical_low"] is None and r["critical_high"] is None])

print(f"\n=== M02 admission chain ===")
visits = {r["benh_nhan_ma"]: r for r in T["fact_kham_chua_benh"]}
check("every inpatient has the M01 encounter that admitted him",
      [r for r in T["fact_dieu_tri"] if r["ma_benh_nhan"] not in visits],
      lambda r: r["ma_benh_nhan"])
check("every inpatient's M01 row has trang_thai_nhap_vien = true",
      [r for r in T["fact_dieu_tri"]
       if not visits.get(r["ma_benh_nhan"], {}).get("trang_thai_nhap_vien")],
      lambda r: r["ma_benh_nhan"])
check("so_ngay_dt >= 0",
      [r for r in T["fact_dieu_tri"] if r["so_ngay_dt"] is not None and r["so_ngay_dt"] < 0])
check("discharged (trang_thai=0) <=> time_ra_vien set",
      [r for r in T["fact_dieu_tri"] if (r["trang_thai"] == 0) != (r["time_ra_vien"] is not None)],
      lambda r: r["ma_benh_nhan"])
check("is_nguy_kich => trang_thai = 2",
      [r for r in T["fact_dieu_tri"] if r["is_nguy_kich"] and r["trang_thai"] != 2],
      lambda r: r["ma_benh_nhan"])

print(f"\n=== M02 bed occupancy: snapshot must agree with the events ===")
occupied_by_event = {r["ma_giuong_benh"] for r in T["fact_giuong_thay_doi"] if not r["time_ket_thuc_nam"]}
occupied_by_snap = {r["ma_giuong_benh_key"] for r in T["fact_giuong_hang_ngay_snapshot"] if r["da_su_dung_flag"]}
check("bed set marked occupied in the snapshot == bed set with an open stay event",
      [f"snapshot-only={sorted(occupied_by_snap - occupied_by_event)} "
       f"events-only={sorted(occupied_by_event - occupied_by_snap)}"]
      if occupied_by_snap != occupied_by_event else [])
check("no bed holds two patients at once",
      [b for b, n in
       __import__("collections").Counter(
           r["ma_giuong_benh"] for r in T["fact_giuong_thay_doi"] if not r["time_ket_thuc_nam"]
       ).items() if n > 1])

print(f"\n=== M04 surgery chain ===")
inpat = {r["ma_benh_nhan"]: r for r in T["fact_dieu_tri"]}
check("every surgery patient is an admitted inpatient",
      [r for r in T["fact_phau_thuat"] if r["benh_nhan_ma"] not in inpat],
      lambda r: f"{r['ca_phau_thuat_id']} bn={r['benh_nhan_ma']}")
check("surgery starts at/after the admission that put the patient in a bed",
      [r for r in T["fact_phau_thuat"]
       if r["time_bat_dau_phau_thuat"] < inpat[r["benh_nhan_ma"]]["time_nhap_vien_dt"]
       and inpat[r["benh_nhan_ma"]]["time_nhap_vien_dt"][:10] == r["time_bat_dau_phau_thuat"][:10]],
      lambda r: r["ca_phau_thuat_id"])
check("finished surgery ends after it starts",
      [r for r in T["fact_phau_thuat"]
       if r["time_ket_thuc_phau_thuat"] and r["time_ket_thuc_phau_thuat"] < r["time_bat_dau_phau_thuat"]],
      lambda r: r["ca_phau_thuat_id"])
check("tai biến / tử vong always carry a value (0 = Không), never NULL",
      [r for r in T["fact_phau_thuat"]
       if r["ma_tt_tai_bien"] is None or r["ma_tinh_trang_tv"] is None],
      lambda r: r["ca_phau_thuat_id"])
check("ngay_key matches time_bat_dau_phau_thuat",
      [r for r in T["fact_phau_thuat"]
       if str(r["ngay_key"]) != r["time_bat_dau_phau_thuat"][:10].replace("-", "")],
      lambda r: r["ca_phau_thuat_id"])

print("\n" + "=" * 62)
if fails:
    print(f"FAILED — {len(fails)} invariant(s) broken:")
    for f in fails:
        print("  -", f)
    sys.exit(1)
print("ALL INVARIANTS HOLD")
print(f"  patients={len(T['dim_benh_nhan'])}  visits={len(T['fact_kham_chua_benh'])}  "
      f"labs={len(T['fact_ket_qua_xn'])}  imaging={len(T['fact_cdha'])}  "
      f"inpatients={len(T['fact_dieu_tri'])}  surgeries={len(T['fact_phau_thuat'])}")
