#!/usr/bin/env python3
"""seed_connected_50 — 50 patient records, one operating day, CONNECTED across M01-M04.

WHY THIS EXISTS
---------------
The previous seed generated each page's data independently. Result: M01's visit was BN032,
M03's lab result was BN040, M02's inpatient was BN047 and M04's surgery was BN003 — three
months out of alignment. Nothing could be cross-checked, because no patient existed in two
places at once, and a visit could carry trang_thai_xn_id = 6 ("kết quả đã trả") while every
one of its lab timestamps was NULL.

Here ONE patient population drives every fact. A patient who shows as "chờ CLS" on M01 HAS a
matching row in fact_ket_qua_xn; a patient on M02's ward list HAS the M01 encounter that
admitted him; a surgery in M04 belongs to a patient who is in a bed in M02.

SHAPE, NOT SCHEMA REPLICATION
-----------------------------
Every record matches the CURRENT raw JSON on MinIO field-for-field, including the two
inherited key-name mismatches, because BE's repositories already join around them:
  * fact_ket_qua_xn.ma_xn      -> dim_xet_nghiem.ma_dv_xn
  * fact_phau_thuat.ma_dich_vu -> dim_dich_vu.ma_dv_phau_thuat
Renaming them here would break the deployed queries. They are reported, not "fixed".
Likewise fact_cdha uses ma_modality (the real column), not the spec's ma_nhom_dv_cdha.

ONE DAY, ON PURPOSE
-------------------
m03 and m04 repositories anchor on the LATEST DATE THAT HAS DATA, not current_date, so a
split-day seed would leave the pages rendering only the newest slice. All same-day activity
lands on DAY. Inpatients are admitted earlier so that ALOS and BOR are not degenerate.

Output: <out>/<table>/ingest_date=<DAY>/<table>_<ts>_<batch>.json  (JSONL, one record/line)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
from datetime import date, datetime, timedelta

DAY = date(2026, 7, 28)
DAY_KEY = int(DAY.strftime("%Y%m%d"))
SOURCE = "seed_connected_50"
RNG = random.Random(20260728)  # deterministic: same input -> byte-identical output

# ---------------------------------------------------------------- reference data (dims)

DEPTS = [
    ("PB001", "Cấp cứu", "Cấp cứu", 6),
    ("PB002", "Khám nội", "Phòng khám", 0),
    ("PB003", "Khám ngoại", "Phòng khám", 0),
    ("PB004", "Ngoại tổng hợp", "Nội trú", 14),
    ("PB005", "Nội tổng hợp", "Nội trú", 16),
    ("PB006", "Hồi sức tích cực", "Nội trú", 8),
    ("PB007", "Chẩn đoán hình ảnh", "Cận lâm sàng", 0),
    ("PB008", "Xét nghiệm", "Cận lâm sàng", 0),
]
CLINIC_DEPTS = ["PB002", "PB003"]
WARD_DEPTS = ["PB004", "PB005", "PB006"]

# trang_thai_kham: the 3 states the Mart sheet defines. The 7 steps of the M01 flow chart are
# DERIVED (chờ CLS <- trang_thai_xn_id, kê đơn <- trang_thai_ylenh_thuoc), exactly as specced.
TT_KHAM = [(1, "Đang chờ"), (2, "Đang khám"), (3, "Đã khám xong")]
# 6 states, matching the Mart sheet's description list. Previous seed had only 5.
TT_XN = [(1, "Chờ xét nghiệm"), (2, "Đã lấy mẫu"), (3, "Đang xét nghiệm"),
         (4, "Đã trả kết quả"), (5, "Đã duyệt KQ"), (6, "Đã đăng ký khám")]
TT_TT = [(1, "Chưa tạm ứng"), (2, "Đã tạm ứng"), (3, "Đã thanh toán")]
# 3 states. Previous seed shipped ONE row (id 0) while fact_dieu_tri.trang_thai was 1 -> dangling.
TT_DT = [(0, "Xuất viện"), (1, "Đang điều trị"), (2, "Nguy kịch")]
TT_GIUONG = [(1, "Gán giường"), (2, "Chuyển giường"), (3, "Trả giường")]
# 3 groups. Previous seed shipped 2, so M03's "Vi sinh" card could never render.
NHOM_XN = [("NHOM_HH", "Huyết học", 60), ("NHOM_SH", "Sinh hóa", 45), ("NHOM_VS", "Vi sinh", 1440)]
XET_NGHIEM = [
    ("XN_CBC", "Tổng phân tích tế bào máu", "NHOM_HH", "10^9/L", 4.0, 10.0),
    ("XN_PT", "Đông máu PT", "NHOM_HH", "giây", 10.0, 14.0),
    ("XN_GLU", "Glucose máu", "NHOM_SH", "mmol/L", 3.9, 6.4),
    ("XN_CRE", "Creatinin", "NHOM_SH", "µmol/L", 62.0, 106.0),
    ("XN_K", "Kali máu", "NHOM_SH", "mmol/L", 3.5, 5.0),
    ("XN_TRO", "Troponin I", "NHOM_SH", "ng/mL", 0.0, 0.04),
    ("XN_CRP", "CRP", "NHOM_SH", "mg/L", 0.0, 5.0),
    ("XN_CAY", "Cấy máu", "NHOM_VS", "", None, None),
]
CRITICAL = [("XN_K", 2.5, 6.5, "mmol/L"), ("XN_TRO", None, 0.5, "ng/mL"), ("XN_GLU", 2.8, 22.0, "mmol/L")]
TT_CLS = [("TT_XN_CD", "Đã chỉ định", "XN"), ("TT_XN_LM", "Đã lấy mẫu", "XN"),
          ("TT_XN_TH", "Đang thực hiện", "XN"), ("TT_XN_KQ", "Đã trả kết quả", "XN"),
          ("TT_HA_CD", "Đã chỉ định", "CDHA"), ("TT_HA_TH", "Đang thực hiện", "CDHA"),
          ("TT_HA_KQ", "Đã trả kết quả", "CDHA")]
MODALITY = [("MOD_CT", "CT"), ("MOD_MRI", "MRI"), ("MOD_XQ", "X-quang")]
DV_CDHA = [("CT_SO_NAO", "CT sọ não không cản quang", "MOD_CT", 60),
           ("CT_BUNG", "CT bụng có cản quang", "MOD_CT", 90),
           ("MRI_SO_NAO", "MRI sọ não", "MOD_MRI", 120),
           ("XQ_NGUC", "X-quang ngực thẳng", "MOD_XQ", 30),
           ("XQ_KHOP", "X-quang khớp gối", "MOD_XQ", 30)]
PHONG_MO = [(f"OR_{i:02d}", f"Phòng mổ {i:02d}") for i in range(1, 7)]
DICH_VU_PT = [("DV_PT01", "Phẫu thuật nội soi tiêu hóa", 60), ("DV_PT02", "Mổ nội soi ruột thừa", 45),
              ("DV_PT03", "Cắt túi mật nội soi", 90), ("DV_PT04", "Kết hợp xương đùi", 120),
              ("DV_PT05", "Mổ lấy thai", 45), ("DV_PT06", "Cắt u tuyến giáp", 75)]
TAI_BIEN = [(0, "Không"), (1, "Chảy máu trong mổ"), (2, "Tụt huyết áp")]
TU_VONG = [(0, "Không"), (1, "Tử vong trong 24h")]
DVT = [("DVT01", "Cái"), ("DVT02", "Bộ"), ("DVT03", "Gói")]
VAT_TU = [("VT001", "Gạc vô trùng", "DVT03"), ("VT002", "Chỉ khâu tiêu", "DVT01"),
          ("VT003", "Dao mổ điện", "DVT01"), ("VT009", "Băng dán vết mổ", "DVT01")]

HO = ["Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Phan", "Vũ", "Đặng", "Bùi", "Đỗ", "Ngô", "Mai"]
DEM = ["Văn", "Thị", "Bá", "Đức", "Minh", "Thu", "Hoài", "Quang", "Xuân"]
TEN = ["An", "Bình", "Chi", "Dũng", "Hạnh", "Hiền", "Khang", "Lan", "Minh", "Nam",
       "Oanh", "Phúc", "Quân", "Sơn", "Trang", "Uyên", "Vân", "Yến", "Bảo", "Chinh"]


def full_name(i: int) -> str:
    return f"{HO[i % len(HO)]} {DEM[i % len(DEM)]} {TEN[i % len(TEN)]}"


def ts(h: int, m: int) -> str:
    """Same-day wall-clock stamp in the raw's format: naive ISO, no timezone."""
    return datetime(DAY.year, DAY.month, DAY.day, h, m).strftime("%Y-%m-%dT%H:%M:%S")


def iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


# ---------------------------------------------------------------- the 50 journeys

# Cohorts. Every patient has an M01 encounter -- that is the "50 records". Deeper pages are
# reached only by the patients whose journey actually goes there, which is what makes a
# cross-page check meaningful.
COHORTS = (
    [("OUT_DONE", 12), ("OUT_INPROGRESS", 8)]        # M01 only            -> 20
    + [("LAB", 8), ("IMAGING", 4)]                   # M01 + M03           -> 12
    + [("EMERGENCY_ADMIT", 10)]                      # M01 + M02 (+M03)    -> 10
    + [("SURGERY", 8)]                               # M01 + M02 + M03 + M04 -> 8
)


def build_patients():
    patients, idx = [], 0
    for kind, n in COHORTS:
        for _ in range(n):
            idx += 1
            patients.append({
                "ma": f"BN{idx:03d}",
                "ten": full_name(idx),
                "kind": kind,
                "gioi_tinh": "Nữ" if idx % 2 == 0 else "Nam",
                "ngay_sinh": (date(1950, 1, 1) + timedelta(days=RNG.randint(0, 26000))).isoformat(),
            })
    assert len(patients) == 50, len(patients)
    return patients


def build(out_dir: str):
    P = build_patients()
    tables: dict[str, list] = {}

    def emit(table: str, row: dict):
        tables.setdefault(table, []).append(row)

    # ---- dimensions -------------------------------------------------------
    for ma, ten, loai, giuong in DEPTS:
        emit("dim_phong_ban", {"ma_phong_ban": ma, "ten_phong_ban": ten,
                               "loai_phong_ban": loai, "so_giuong": str(giuong)})

    staff = []
    roles = [("BS điều trị", 18), ("BS phẫu thuật", 8), ("BS gây mê", 5),
             ("BS đọc", 4), ("Điều dưỡng", 15)]
    sid = 0
    for role, n in roles:
        for _ in range(n):
            sid += 1
            dept = DEPTS[sid % len(DEPTS)][0]
            code = f"NV{sid:03d}"
            staff.append({"ma": code, "vai_tro": role, "khoa": dept})
            emit("dim_nhan_vien", {"ma_nhan_vien": code, "ten_nhan_vien": full_name(sid + 7),
                                   "vai_tro": role, "ma_khoa": dept,
                                   "khoa": dict((d[0], d[1]) for d in DEPTS)[dept],
                                   "gioi_tinh": "Nữ" if sid % 2 else "Nam"})

    def pick(role):
        c = [s for s in staff if s["vai_tro"] == role]
        return RNG.choice(c)["ma"]

    for p in P:
        emit("dim_benh_nhan", {
            "ma_benh_nhan": p["ma"], "ten_benh_nhan": p["ten"], "gioi_tinh": p["gioi_tinh"],
            "ngay_sinh": p["ngay_sinh"],
            "dia_chi": f"Số {RNG.randint(1, 200)}, P. {RNG.choice(['Hai Bà Trưng','Đống Đa','Ba Đình','Cầu Giấy'])}, Hà Nội",
            "so_dien_thoai": f"09{RNG.randint(10000000, 99999999)}",
            "so_bhyt": f"DN1{RNG.randint(10000000000, 99999999999)}",
        })

    # beds: enough that BOR lands in a plausible band rather than 0% or 100%
    beds = []
    for dept in WARD_DEPTS:
        cap = dict((d[0], d[3]) for d in DEPTS)[dept]
        for i in range(cap):
            code = f"G{len(beds) + 1:03d}"
            beds.append({"ma": code, "khoa": dept})
            emit("dim_giuong_benh", {"ma_giuong_benh": code, "ma_buong": f"P{100 + i // 4}",
                                     "loai_giuong": "Hồi sức" if dept == "PB006" else "Thường",
                                     "is_su_dung": True})

    for i, (k, v) in enumerate(TT_KHAM):
        emit("dim_trang_thai_kham", {"trang_thai_kham_id": k, "trang_thai_kham_desc": v})
    for k, v in TT_XN:
        emit("dim_trang_thai_xn", {"trang_thai_xn_id": k, "trang_thai_xn_desc": v})
    for k, v in TT_TT:
        emit("dim_tt_thanh_toan", {"ma_tt_thanh_toan": k, "ma_thanh_toan_decs": v})
    for k, v in TT_DT:
        emit("dim_trang_thai_dt", {"trang_thai_dt_id": k, "ten_trang_thai_dt": v})
    for k, v in TT_GIUONG:
        emit("dim_loai_su_kien_giuong", {"loai_su_kien_giuong_id": k, "ten_loai_su_kien_giuong": v})
    for k, v, tat in NHOM_XN:
        emit("dim_nhom_xn", {"ma_nhom_xn": k, "ten_nhom_xn": v, "tat_tieu_chuan_phut": tat})
    for ma, ten, nhom, dv, lo, hi in XET_NGHIEM:
        # NOTE ma_dv_xn, not ma_xn -- fact_ket_qua_xn.ma_xn points here (inherited mismatch).
        emit("dim_xet_nghiem", {"ma_dv_xn": ma, "ten_xn": ten, "ma_nhom_xn": nhom,
                                "don_vi": dv, "ref_low": lo, "ref_high": hi})
    for ma, lo, hi, dv in CRITICAL:
        emit("dim_nguong_critical", {"ma_xn": ma, "critical_low": lo, "critical_high": hi, "don_vi": dv})
    for ma, ten, loai in TT_CLS:
        emit("dim_trang_thai_cls", {"ma_trang_thai": ma, "ten_trang_thai": ten, "loai": loai})
    for ma, ten in MODALITY:
        emit("dim_nhom_dv_cdha", {"ma_nhom_dv_cdha": ma, "ten_nhom_dv_cdha": ten})
    for ma, ten, mod, tat in DV_CDHA:
        emit("dim_dich_vu_cdha", {"ma_dv_cdha": ma, "ten_dv_cdha": ten,
                                  "ma_modality": mod, "tat_tieu_chuan_phut": tat})
    for ma, ten in PHONG_MO:
        emit("dim_phong_mo", {"ma_phong_mo": ma, "ten_phong_mo": ten})
    for ma, ten, tc in DICH_VU_PT:
        # NOTE ma_dv_phau_thuat -- fact_phau_thuat.ma_dich_vu points here (inherited mismatch).
        emit("dim_dich_vu", {"ma_dv_phau_thuat": ma, "ten_dv_phau_thuat": ten,
                             "time_tieu_chuan_phau_thuat": tc})
    for k, v in TAI_BIEN:
        emit("dim_tai_bien", {"ma_tt_tai_bien": k, "mo_ta_tt_tai_bien": v})
    for k, v in TU_VONG:
        emit("dim_tu_vong", {"ma_tinh_trang_tv": k, "mo_ta_tinh_trang_tv": v})
    for k, v in DVT:
        emit("dim_dvt", {"dvt_ma": k, "dvt_ten": v})

    for off in range(-60, 3):
        d = DAY + timedelta(days=off)
        emit("dim_date", {"ngay_key": int(d.strftime("%Y%m%d")), "ngay_day_du": d.isoformat(),
                          "ngay": d.day, "thang": d.month, "quy": (d.month - 1) // 3 + 1,
                          "nam": d.year,
                          "thu_trong_tuan": ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm",
                                             "Thứ Sáu", "Thứ Bảy", "Chủ Nhật"][d.weekday()],
                          "is_cuoi_tuan": d.weekday() >= 5, "is_ngay_le": False})
    for h in range(24):
        emit("dim_time", {"time_key": h, "gio": h, "phut": 0,
                          "khung_gio": "Ca đêm" if h < 6 or h >= 22 else
                                       ("Ca sáng" if h < 14 else "Ca chiều")})

    # ---- facts, all derived from the same journeys ------------------------
    kq_id = 0
    cdha_id = 0
    dt_id = 900000
    bed_ev = 770000
    occupied: dict[str, dict] = {}   # bed -> stay, so the snapshot cannot contradict the events
    surgeries = []

    for n, p in enumerate(P, start=1):
        kind = p["kind"]
        emergency = kind == "EMERGENCY_ADMIT"
        dept = "PB001" if emergency else RNG.choice(CLINIC_DEPTS)
        reg_h, reg_m = 7 + (n * 11) % 9, (n * 17) % 60
        t_reg = datetime(DAY.year, DAY.month, DAY.day, reg_h, reg_m)

        # milestone chain -- every later stamp is derived from the previous one, so the
        # ordering invariant holds by construction and durations can never go negative.
        # A slice of OUT_INPROGRESS is left NOT yet called in, so M01's "Chờ khám" step and
        # the "chờ tối đa" alert have real rows behind them instead of rendering 0.
        still_waiting = kind == "OUT_INPROGRESS" and n % 2 == 0
        t_start = None if still_waiting else t_reg + timedelta(minutes=RNG.randint(8, 55))
        has_lab = kind in ("LAB", "EMERGENCY_ADMIT", "SURGERY")
        has_img = kind in ("IMAGING", "SURGERY")
        in_progress = kind == "OUT_INPROGRESS"

        t_cls = (t_start + timedelta(minutes=RNG.randint(5, 20))) if (t_start and (has_lab or has_img)) else None
        t_sample = t_cls + timedelta(minutes=RNG.randint(4, 18)) if (t_cls and has_lab) else None
        t_machine = t_sample + timedelta(minutes=RNG.randint(10, 35)) if t_sample else None
        # ~1 in 4 lab journeys deliberately stops mid-flight (sampled / on the analyser but not
        # returned) so M03's "Mẫu đang xử lý" and the funnel's middle steps are populated.
        lab_done = t_machine is not None and not (in_progress or n % 4 == 0)
        t_result = t_machine + timedelta(minutes=RNG.randint(12, 60)) if lab_done else None

        finished = (not in_progress and kind != "EMERGENCY_ADMIT") or kind == "SURGERY"
        # Anchor on the LATEST milestone reached, not on t_start: an imaging-only visit has
        # time_chi_dinh_cls but no lab stamps, and anchoring on t_start put the prescription
        # BEFORE the order it followed. Caught by the ordering invariant, not by review.
        reached = [x for x in (t_start, t_cls, t_sample, t_machine, t_result) if x]
        t_order = (max(reached) + timedelta(minutes=RNG.randint(5, 25))) if (finished and reached) else None
        t_pay = t_order + timedelta(minutes=RNG.randint(3, 20)) if t_order else None
        t_drug = t_pay + timedelta(minutes=RNG.randint(2, 15)) if t_pay else None
        t_done = t_drug + timedelta(minutes=RNG.randint(1, 10)) if t_drug else None

        # statuses DERIVED from the stamps -- never assigned independently. This is the exact
        # defect in the old seed (trang_thai_xn_id=6 on a visit with no lab rows at all).
        if t_done:
            tt_kham = 3
        elif t_start:
            tt_kham = 2
        else:
            tt_kham = 1
        if not has_lab:
            tt_xn = 6                      # "Đã đăng ký khám" = no lab in this visit
        elif t_result:
            tt_xn = 4
        elif t_machine:
            tt_xn = 3
        elif t_sample:
            tt_xn = 2
        else:
            tt_xn = 1
        tt_pay = 3 if t_pay else (2 if emergency else 1)
        assigned = not (emergency and n % 5 == 0)   # a few unassigned emergencies, on purpose

        emit("fact_kham_chua_benh", {
            "so_kham_benh_id": f"SK{DAY_KEY}-{n:04d}",
            "benh_nhan_ma": p["ma"], "benh_nhan_ten": p["ten"],
            "ma_nhan_vien": pick("BS điều trị") if assigned else None,
            "ma_phong_ban": dept,
            "trang_thai_kham_id": tt_kham, "trang_thai_xn_id": tt_xn,
            "ma_tt_thanh_toan": tt_pay,
            "trang_thai_ylenh_thuoc": "Đã có y lệnh" if t_order else "Chưa có y lệnh",
            "is_ca_cap_cuu": emergency, "is_phan_cong_KCB": assigned,
            "trang_thai_nhap_vien": kind in ("EMERGENCY_ADMIT", "SURGERY"),
            "time_dang_ky_kham": iso(t_reg),
            "time_bat_dau_kham": iso(t_start) if t_start else None,
            "time_chi_dinh_cls": iso(t_cls) if t_cls else None,
            "time_lay_mau": iso(t_sample) if t_sample else None,
            "time_chay_may_xn": iso(t_machine) if t_machine else None,
            "time_tra_ket_qua_xn": iso(t_result) if t_result else None,
            "time_ra_ylenh": iso(t_order) if t_order else None,
            "time_thanh_toan": iso(t_pay) if t_pay else None,
            "time_xuat_thuoc": iso(t_drug) if t_drug else None,
            "time_hoan_thanh": iso(t_done) if t_done else None,
        })

        # --- M03 labs: exist for exactly the patients whose M01 status claims a lab
        if has_lab:
            for ma_xn, ten, nhom, dv, lo, hi in RNG.sample(XET_NGHIEM, RNG.randint(1, 3)):
                kq_id += 1
                crit = dict((c[0], c) for c in CRITICAL).get(ma_xn)
                val = None
                is_crit = False
                if t_result and lo is not None:
                    if crit and kq_id % 11 == 0:                 # a few genuine critical values
                        val = round((crit[2] or hi) * 1.8, 2)
                        is_crit = True
                    else:
                        val = round(RNG.uniform(lo * 0.9, hi * 1.1), 2)
                state = "TT_XN_KQ" if t_result else ("TT_XN_TH" if t_machine else
                                                     ("TT_XN_LM" if t_sample else "TT_XN_CD"))
                emit("fact_ket_qua_xn", {
                    "id_kq_xn": kq_id, "ma_benh_nhan": p["ma"], "ma_xn": ma_xn,
                    "ma_bs_dieu_tri": pick("BS điều trị"), "ma_khoa_cd": dept,
                    "ma_trang_thai_cls": state,
                    "date_key_chi_dinh": DAY_KEY,
                    "date_key_tra_kq": DAY_KEY if t_result else None,
                    "ma_mau": f"MAU{DAY_KEY}{kq_id:04d}", "ma_phieu_cd": f"PCD{DAY_KEY}{kq_id:04d}",
                    "gia_tri_so": val, "gia_tri_text": (str(val) if val is not None else None),
                    "don_vi": dv, "ref_low": lo, "ref_high": hi,
                    "critical_low": crit[1] if crit else None,
                    "critical_high": crit[2] if crit else None,
                    "is_critical": is_crit,
                    "is_abnormal": bool(val is not None and hi is not None and val > hi),
                    "t_chi_dinh": iso(t_cls), "t_lay_mau": iso(t_sample) if t_sample else None,
                    "t_thuc_hien": iso(t_machine) if t_machine else None,
                    "t_tra_kq": iso(t_result) if t_result else None,
                    # TAT is the measured difference, never an independent number
                    "tat_phut": int((t_result - t_sample).total_seconds() // 60) if (t_result and t_sample) else None,
                })

        # --- M03 imaging
        if has_img:
            cdha_id += 1
            # Round-robin the modality instead of sampling: random choice left ZERO CT cases,
            # which blanks M03's CT card, its TAT and the "Hàng chờ CT" alert.
            ma_dv, ten_dv, mod, tat_std = DV_CDHA[cdha_id % len(DV_CDHA)]
            t_img_done = t_result or (t_cls + timedelta(minutes=RNG.randint(20, 90)) if t_cls else None)
            # every 3rd study stays unread -> a real CĐHA queue
            done = t_img_done is not None and not in_progress and cdha_id % 3 != 0
            emit("fact_cdha", {
                "id_cdha": cdha_id, "ma_benh_nhan": p["ma"], "ma_dv_cdha": ma_dv,
                "ma_modality": mod,           # the REAL column; spec's ma_nhom_dv_cdha does not exist
                "ma_bs_doc": pick("BS đọc"), "ma_khoa_cd": "PB007",
                "ma_trang_thai": "TT_HA_KQ" if done else "TT_HA_CD",
                "date_key_chi_dinh": DAY_KEY, "date_key_tra_kq": DAY_KEY if done else None,
                "ma_phieu_cd": f"PCD{DAY_KEY}{9000 + cdha_id}",
                "accession_number": f"ACC{DAY_KEY}{cdha_id:05d}",
                "t_chi_dinh": iso(t_cls), "t_thuc_hien": iso(t_cls + timedelta(minutes=15)) if t_cls else None,
                "t_tra_kq": iso(t_img_done) if done else None,
                "tat_phut": int((t_img_done - t_cls).total_seconds() // 60) if (done and t_cls) else None,
            })

        # --- M02 admission: only for patients whose M01 row says trang_thai_nhap_vien
        if kind in ("EMERGENCY_ADMIT", "SURGERY"):
            dt_id += 1
            ward = RNG.choice(WARD_DEPTS)
            free = [b for b in beds if b["khoa"] == ward and b["ma"] not in occupied]
            if not free:
                free = [b for b in beds if b["ma"] not in occupied]
            bed = free[0]
            # admitted 0-9 days ago so ALOS/BOR are not degenerate; still >= the exam that admitted him
            days_ago = RNG.randint(0, 9)
            t_admit = t_start + timedelta(minutes=RNG.randint(30, 180)) if days_ago == 0 \
                else datetime(DAY.year, DAY.month, DAY.day, 9, 0) - timedelta(days=days_ago)
            discharged = days_ago >= 7 and kind != "SURGERY"
            t_out = t_admit + timedelta(days=days_ago - 1, hours=4) if discharged else None
            los = round(((t_out or datetime(DAY.year, DAY.month, DAY.day, 12, 0)) - t_admit)
                        .total_seconds() / 86400, 2)
            critical = kind == "SURGERY" and n % 7 == 0
            state = 0 if discharged else (2 if critical else 1)

            emit("fact_dieu_tri", {
                "luot_dieu_tri_id": dt_id, "ma_benh_nhan": p["ma"], "ma_phong_ban": ward,
                "ma_bac_si_dt": pick("BS điều trị"), "ma_giuong_benh": bed["ma"],
                "time_nhap_vien_dt": iso(t_admit), "trang_thai": state,
                "time_ra_vien": iso(t_out) if t_out else None,
                "so_ngay_dt": los, "is_nguy_kich": critical,
            })
            bed_ev += 1
            emit("fact_giuong_thay_doi", {
                "thay_doi_giuong_id": bed_ev, "luot_dieu_tri_id": dt_id, "ma_benh_nhan": p["ma"],
                "loai_su_kien_giuong_id": 3 if discharged else 1, "ma_phong_ban": ward,
                "ma_giuong_benh": bed["ma"], "time_bat_dau_nam": iso(t_admit),
                "time_ket_thuc_nam": iso(t_out) if t_out else None, "so_ngay_dt": los,
                "reason": "Trả giường - ra viện" if discharged else
                          ("Nhập viện cấp cứu" if emergency else "Nhập viện phẫu thuật"),
            })
            if not discharged:
                occupied[bed["ma"]] = {"bn": p["ma"], "dt": dt_id, "khoa": ward}

            # --- M04 surgery: belongs to a patient who is admitted and in a bed
            if kind == "SURGERY":
                ma_dv, ten_dv, std = RNG.choice(DICH_VU_PT)
                # Keep the whole case inside the operating day. A surgery running past midnight
                # puts time_ket_thuc on D+1 while ngay_key stays on D -- the exact split BE warns
                # about in m04/common/repository.py, and not something a first FE check should
                # have to reason about.
                t_op = datetime(DAY.year, DAY.month, DAY.day, 7 + (len(surgeries) * 2) % 11,
                                (n * 13) % 60)
                if t_op < max(t_admit, t_start or t_admit):
                    t_op = max(t_admit, t_start or t_admit) + timedelta(minutes=45)
                ongoing = n % 8 == 0                      # a couple still on the table
                t_op_end = None if ongoing else min(
                    t_op + timedelta(minutes=std + RNG.randint(-15, 45)),
                    datetime(DAY.year, DAY.month, DAY.day, 22, 30))
                sid_ = f"PT{DAY_KEY}-{len(surgeries) + 1:03d}"
                surgeries.append(sid_)
                emit("fact_phau_thuat", {
                    "ca_phau_thuat_id": sid_, "benh_nhan_ma": p["ma"], "benh_nhan_ten": p["ten"],
                    "ma_phong_ban": ward, "ma_phong_mo": PHONG_MO[len(surgeries) % len(PHONG_MO)][0],
                    "ma_dich_vu": ma_dv,      # -> dim_dich_vu.ma_dv_phau_thuat
                    "ten_dich_vu": ten_dv,    # denormalised on purpose: most widgets skip the dim
                    "phuong_phap_pttt": RNG.choice(["Nội soi", "Mổ mở", "Nội soi hỗ trợ"]),
                    "phuong_phap_vo_cam": RNG.choice(["Gây mê nội khí quản", "Gây tê tủy sống"]),
                    "time_bat_dau_phau_thuat": iso(t_op),
                    "time_ket_thuc_phau_thuat": iso(t_op_end) if t_op_end else None,
                    "time_tieu_chuan_phau_thuat": std,   # THRESHOLD, not a measure
                    "ma_trang_thai_phong_mo": 3 if ongoing else 2,
                    "bac_si_pt": pick("BS phẫu thuật"), "phu_mo_1": pick("BS phẫu thuật"),
                    "phu_mo_2": pick("Điều dưỡng"), "bac_si_gay_me": pick("BS gây mê"),
                    "phu_me_1": pick("Điều dưỡng"), "phu_me_2": pick("Điều dưỡng"),
                    "dieu_duong": pick("Điều dưỡng"),
                    # 0 = "Không" on BOTH -- every case carries a value, so widgets count <> 0
                    # Index on the SURGERY, not the patient: n % 13 never fired across 8 cases,
                    # so the tai-biến widget always showed 0 and could not be told from a broken query.
                    "ma_tt_tai_bien": 1 if len(surgeries) % 4 == 0 else 0,
                    "ma_tinh_trang_tv": 0,
                    "ngay_key": DAY_KEY,
                })
                for j, (vm, vt, dv_ma) in enumerate(RNG.sample(VAT_TU, RNG.randint(2, 4)), start=1):
                    emit("fact_vat_tu_phau_thuat", {
                        "vat_tu_ca_mo_id": f"{sid_}-{j:02d}", "ca_phau_thuat_id": sid_,
                        "ma_vat_tu": vm, "ten_vat_tu": vt,
                        "so_luong": RNG.randint(1, 6), "dvt_ma": dv_ma,
                    })

    # --- M02 daily snapshot: derived from `occupied`, so it CANNOT contradict the bed events
    snap = 0
    for b in beds:
        snap += 1
        occ = occupied.get(b["ma"])
        emit("fact_giuong_hang_ngay_snapshot", {
            "snapshot_key": snap, "ngay_key": DAY_KEY, "ma_giuong_benh_key": b["ma"],
            "ma_phong_ban": b["khoa"], "da_su_dung_flag": occ is not None,
            "ma_benh_nhan_key": occ["bn"] if occ else None,
            "luot_dieu_tri_id": occ["dt"] if occ else None,
            "so_gio_su_dung": 24.0 if occ else 0.0,
        })

    emit("fact_pacs_storage", {"date_key": DAY_KEY, "time_key": 0,
                               "dung_luong_da_dung_gb": 14820.5, "tong_dung_luong_gb": 20000.0,
                               "ty_le_su_dung": 74.1})

    write(tables, out_dir)
    return tables, P, occupied, beds


def write(tables: dict[str, list], out_dir: str):
    stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    for name, rows in tables.items():
        batch = hashlib.sha256(f"{name}{stamp}".encode()).hexdigest()[:8]
        d = os.path.join(out_dir, name, f"ingest_date={DAY.isoformat()}")
        os.makedirs(d, exist_ok=True)
        path = os.path.join(d, f"{name}_{stamp}_{batch}.json")
        now = datetime.now().astimezone().isoformat()
        with open(path, "w", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps({**r, "_ingested_at": now, "_batch_id": batch,
                                     "_source": SOURCE}, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="seed_out_connected")
    a = ap.parse_args()
    t, P, occ, beds = build(a.out)
    print(f"day={DAY}  tables={len(t)}  rows={sum(len(v) for v in t.values())}")
    for k in sorted(t):
        print(f"  {k:34s} {len(t[k]):5d}")
