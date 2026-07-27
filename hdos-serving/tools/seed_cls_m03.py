#!/usr/bin/env python3
"""Sinh dữ liệu Cận lâm sàng (M03) và nạp qua API ingest → raw + silver.

VÌ SAO CẦN: khác M04 (đã có sẵn NDJSON ở raw, chỉ cần replay), M03 CHƯA CÓ GÌ —
không thư mục raw nào, không bảng silver nào. Bên .66 chưa bắn dữ liệu CLS lần nào.
Script này dựng bộ dữ liệu mẫu đúng theo spec M03 để 6 widget LIS/PACS có số mà
hiển thị, và để đối chiếu công thức trước khi dữ liệu thật về.

⚠️ ĐÂY LÀ DỮ LIỆU MẪU. Mọi lô đều gắn `source="seed_cls_m03"` nên tra ngược được
bằng cột `_source` ở raw lẫn silver:
    SELECT count(*) FROM fact_ket_qua_xn WHERE _source = 'seed_cls_m03'
Khi dữ liệu thật về, bắn cùng khoá là ĐÈ LÊN (silver upsert theo khoá tự nhiên),
không nhân đôi.

TÍNH TOÀN VẸN THAM CHIẾU: mã bệnh nhân / nhân viên / phòng ban ĐỌC TỪ dim đã nằm
trong kho, không bịa — fact trỏ vào hàng có thật thì join mới ra dữ liệu.

BỘ DỮ LIỆU CỐ Ý CHẠM ĐỦ CÁC NHÁNH mà giao diện phải xử lý:
  · Huyết học TAT dưới chuẩn (xanh) · Sinh hóa vượt chuẩn (cam)
  · Vi sinh KHÔNG khai ngưỡng chuẩn → cờ ok = NULL, thanh xám ("chưa có mốc để
    so", không phải "đạt") — nhánh dễ hiện nhầm nhất nên phải có mẫu để kiểm
  · ca chưa trả kết quả (mẫu đang xử lý) · ca CT chưa chụp (hàng chờ)
  · kết quả định lượng lẫn định tính (gia_tri_so vs gia_tri_text)
  · vài kết quả vượt ngưỡng nguy kịch để bảng Critical Values có dòng

Chạy TRONG container hdos-serving:
    docker cp tools/seed_cls_m03.py hdos-serving:/tmp/
    docker exec hdos-serving python /tmp/seed_cls_m03.py --days 3
"""

import argparse
import json
import os
import random
import sys
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta

import boto3
import botocore.config

API = os.environ.get("REPLAY_API", "http://localhost:8000")
BUCKET = os.environ.get("MINIO_BUCKET_HDOS", "hdos-warehouse")
RAW_PREFIX = os.environ.get("HDOS_RAW_PREFIX", "hdos-raw")
SOURCE = "seed_cls_m03"

# ── Danh mục XN ───────────────────────────────────────────────────────────────
# tat_tieu_chuan_phut = None cho Vi sinh CÓ CHỦ Ý: nuôi cấy vi sinh không có mốc
# chung (24–72h tuỳ loại), và đây là mẫu để kiểm nhánh "chưa có ngưỡng để so".
NHOM_XN = [
    ("NHOM_HH", "Huyết học", 60),
    ("NHOM_SH", "Sinh hóa", 45),
    ("NHOM_VS", "Vi sinh", None),
]

# (ma, ten, nhom, don_vi, ref_low, ref_high)
XET_NGHIEM = [
    ("XN_CBC", "Tổng phân tích tế bào máu", "NHOM_HH", "10^9/L", 4.0, 10.0),
    ("XN_HGB", "Huyết sắc tố", "NHOM_HH", "g/L", 120.0, 160.0),
    ("XN_PLT", "Tiểu cầu", "NHOM_HH", "10^9/L", 150.0, 400.0),
    ("XN_GLU", "Glucose máu", "NHOM_SH", "mmol/L", 3.9, 6.4),
    ("XN_K", "Kali máu", "NHOM_SH", "mmol/L", 3.5, 5.0),
    ("XN_NA", "Natri máu", "NHOM_SH", "mmol/L", 135.0, 145.0),
    ("XN_CRE", "Creatinin", "NHOM_SH", "umol/L", 62.0, 106.0),
    ("XN_TRO", "Troponin I", "NHOM_SH", "ng/mL", 0.0, 0.04),
    ("XN_CUL", "Cấy máu", "NHOM_VS", None, None, None),
    ("XN_URI", "Cấy nước tiểu", "NHOM_VS", None, None, None),
]

# Ngưỡng NGUY KỊCH — thưa hơn danh mục XN, chỉ chỉ số nào vượt là phải báo động ngay.
# LƯU Ý cột khoá tên `ma_xn`, KHÔNG phải `ma_dv_xn` như dim_xet_nghiem (lệch theo spec).
NGUONG_CRITICAL = [
    ("XN_K", 2.5, 6.5, "mmol/L"),
    ("XN_GLU", 2.2, 25.0, "mmol/L"),
    ("XN_TRO", None, 0.5, "ng/mL"),
    ("XN_HGB", 70.0, None, "g/L"),
]

# XN định tính — trả chữ, không trả số.
XN_DINH_TINH = {"XN_CUL", "XN_URI"}

# ── Danh mục CĐHA ─────────────────────────────────────────────────────────────
NHOM_CDHA = [("MOD_CT", "CT"), ("MOD_MRI", "MRI"), ("MOD_XQ", "X-quang")]

DICH_VU_CDHA = [
    ("CT_SO_NAO", "CT sọ não không cản quang", "MOD_CT", 60),
    ("CT_NGUC", "CT ngực có cản quang", "MOD_CT", 90),
    ("CT_BUNG", "CT bụng tổng quát", "MOD_CT", 90),
    ("MRI_SO_NAO", "MRI sọ não", "MOD_MRI", 120),
    ("MRI_COT_SONG", "MRI cột sống thắt lưng", "MOD_MRI", 120),
    ("XQ_NGUC", "X-quang ngực thẳng", "MOD_XQ", 30),
    ("XQ_CHI", "X-quang chi", "MOD_XQ", 30),
]

# ⚠️ MÃ PHẢI DUY NHẤT TOÀN BẢNG: dim_trang_thai_cls khoá MỘT cột dùng chung cho cả
# XN lẫn CĐHA. Đặt trùng mã giữa hai loại thì upsert đè mất một dòng, và join ở
# bảng CĐHA sẽ nhân đôi. Vì thế tiền tố TT_XN_ / TT_HA_.
TRANG_THAI_CLS = [
    ("TT_XN_CD", "Đã chỉ định", "XN"),
    ("TT_XN_LM", "Đã lấy mẫu", "XN"),
    ("TT_XN_TH", "Đang thực hiện", "XN"),
    ("TT_XN_KQ", "Trả kết quả", "XN"),
    # CĐHA chỉ có 3 bậc — không có khâu lấy mẫu.
    ("TT_HA_CD", "Đã chỉ định", "CĐHA"),
    ("TT_HA_TH", "Đang thực hiện", "CĐHA"),
    ("TT_HA_KQ", "Trả kết quả", "CĐHA"),
]

KHUNG_GIO = [(0, "Ca đêm"), (6, "Ca sáng"), (12, "Ca chiều"), (18, "Ca tối")]


def s3_client():
    return boto3.client(
        "s3", endpoint_url=os.environ["MINIO_ENDPOINT"],
        aws_access_key_id=os.environ["AWS_ACCESS_KEY_ID"],
        aws_secret_access_key=os.environ["AWS_SECRET_ACCESS_KEY"],
        region_name=os.environ.get("AWS_REGION", "us-east-1"),
        config=botocore.config.Config(s3={"addressing_style": "path"}),
    )


def doc_dim(s3, table: str, key: str) -> list:
    """Mã của một dim đã nằm ở raw — để FK trỏ vào hàng có thật."""
    out, seen = [], set()
    paginator = s3.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=BUCKET, Prefix=f"{RAW_PREFIX}/{table}/"):
        for o in page.get("Contents", []):
            body = s3.get_object(Bucket=BUCKET, Key=o["Key"])["Body"].read().decode("utf-8")
            for line in body.splitlines():
                if not line.strip():
                    continue
                try:
                    v = json.loads(line).get(key)
                except json.JSONDecodeError:
                    continue
                if v is not None and v not in seen:
                    seen.add(v)
                    out.append(v)
    return out


def post(table: str, rows: list[dict]) -> dict:
    body = json.dumps({"rows": rows, "source": SOURCE}, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        f"{API}/api/v1/ingest/{table}", data=body, method="POST",
        headers={"Content-Type": "application/json"})
    key = os.environ.get("INGEST_API_KEY")
    if key:
        req.add_header("X-API-Key", key)
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        return {"status": "http_error", "code": e.code, "detail": e.read().decode()[:800]}


def iso(dt: datetime) -> str:
    """ISO-8601 ĐỦ NGÀY GIỜ. Gửi tắt '08:15' thì datetime.fromisoformat ném lỗi,
    Silver nuốt và trả NULL — mốc biến mất lặng lẽ, không có 422 nào để lần ra."""
    return dt.isoformat(timespec="seconds")


def sinh_xn(rng, ngay: date, benh_nhan, bac_si, khoa, bat_dau_id: int) -> list[dict]:
    """Kết quả XN của một ngày. Trả về list bản ghi fact_ket_qua_xn."""
    xn_theo_ma = {x[0]: x for x in XET_NGHIEM}
    critical_theo_ma = {c[0]: c for c in NGUONG_CRITICAL}
    # TAT mục tiêu theo nhóm: Huyết học DƯỚI chuẩn 60, Sinh hóa VƯỢT chuẩn 45.
    tat_khoang = {"NHOM_HH": (25, 50), "NHOM_SH": (50, 85), "NHOM_VS": (900, 2000)}

    rows, i = [], bat_dau_id
    for _ in range(rng.randint(55, 70)):
        i += 1
        ma_xn, ten, nhom, don_vi, ref_lo, ref_hi = xn_theo_ma[
            XET_NGHIEM[rng.randrange(len(XET_NGHIEM))][0]]
        t_cd = datetime(ngay.year, ngay.month, ngay.day, 7, 0) + timedelta(
            minutes=rng.randint(0, 660))
        t_lm = t_cd + timedelta(minutes=rng.randint(5, 40))
        lo, hi = tat_khoang[nhom]
        tat = rng.randint(lo, hi)
        t_th = t_lm + timedelta(minutes=rng.randint(5, max(6, tat // 2)))
        t_kq = t_lm + timedelta(minutes=tat)

        # ~18% ca chưa trả kết quả ⇒ "mẫu đang xử lý". Vi sinh chậm nên hay còn treo.
        chua_xong = rng.random() < (0.45 if nhom == "NHOM_VS" else 0.15)

        crit = critical_theo_ma.get(ma_xn)
        c_lo, c_hi = (crit[1], crit[2]) if crit else (None, None)

        gia_tri_so = gia_tri_text = None
        is_crit = is_bat_thuong = None
        if not chua_xong:
            if ma_xn in XN_DINH_TINH:
                gia_tri_text = rng.choice(["Âm tính", "Âm tính", "Dương tính"])
                is_bat_thuong = gia_tri_text == "Dương tính"
                is_crit = False
            else:
                # ~7% ca đẩy ra ngoài ngưỡng nguy kịch để bảng Critical Values có dòng.
                if crit and rng.random() < 0.07:
                    if c_hi is not None and rng.random() < 0.5:
                        gia_tri_so = round(c_hi * rng.uniform(1.05, 1.6), 2)
                    elif c_lo is not None:
                        gia_tri_so = round(c_lo * rng.uniform(0.5, 0.95), 2)
                    else:
                        gia_tri_so = round((c_hi or 1) * 1.2, 2)
                else:
                    lo_ref = ref_lo if ref_lo is not None else 1.0
                    hi_ref = ref_hi if ref_hi is not None else 10.0
                    gia_tri_so = round(rng.uniform(lo_ref * 0.9, hi_ref * 1.1), 2)
                is_bat_thuong = not (
                    (ref_lo is None or gia_tri_so >= ref_lo)
                    and (ref_hi is None or gia_tri_so <= ref_hi))
                is_crit = bool(
                    (c_lo is not None and gia_tri_so < c_lo)
                    or (c_hi is not None and gia_tri_so > c_hi))

        # MỌI KEY đều phải có mặt: schema khai `| None` KHÔNG kèm default nghĩa là
        # "thiếu key thì reject, gửi null thì nhận".
        rows.append({
            "id_kq_xn": i,
            "ma_benh_nhan": rng.choice(benh_nhan),
            "ma_xn": ma_xn,
            "ma_bs_dieu_tri": rng.choice(bac_si),
            "ma_khoa_cd": rng.choice(khoa),
            "ma_trang_thai_cls": "TT_XN_TH" if chua_xong else "TT_XN_KQ",
            "date_key_chi_dinh": int(ngay.strftime("%Y%m%d")),
            "date_key_tra_kq": None if chua_xong else int(t_kq.strftime("%Y%m%d")),
            "ma_mau": f"BC{i:06d}",
            "ma_phieu_cd": f"PCD{i:06d}",
            "gia_tri_so": gia_tri_so,
            "gia_tri_text": gia_tri_text,
            "don_vi": don_vi,
            "ref_low": ref_lo,
            "ref_high": ref_hi,
            "critical_low": c_lo,
            "critical_high": c_hi,
            "is_critical": is_crit,
            "is_abnormal": is_bat_thuong,
            "t_chi_dinh": iso(t_cd),
            "t_lay_mau": iso(t_lm),
            "t_thuc_hien": None if chua_xong else iso(t_th),
            "t_tra_kq": None if chua_xong else iso(t_kq),
            "tat_phut": None if chua_xong else tat,
        })
    return rows


def sinh_cdha(rng, ngay: date, benh_nhan, bac_si, khoa, bat_dau_id: int) -> list[dict]:
    dv_theo_ma = {d[0]: d for d in DICH_VU_CDHA}
    rows, i = [], bat_dau_id
    for _ in range(rng.randint(28, 40)):
        i += 1
        ma_dv, ten_dv, modality, chuan = dv_theo_ma[
            DICH_VU_CDHA[rng.randrange(len(DICH_VU_CDHA))][0]]
        t_cd = datetime(ngay.year, ngay.month, ngay.day, 7, 30) + timedelta(
            minutes=rng.randint(0, 600))
        # TAT CĐHA tính từ CHỈ ĐỊNH (theo công thức cuối bảng spec), nên đã gồm cả
        # thời gian bệnh nhân chờ tới lượt chụp.
        tat = int(chuan * rng.uniform(0.8, 1.7))
        t_th = t_cd + timedelta(minutes=rng.randint(15, max(16, tat - 10)))
        t_kq = t_cd + timedelta(minutes=tat)

        r = rng.random()
        if r < 0.14:            # đã chỉ định, CHƯA chụp ⇒ hàng chờ
            trang_thai, t_th_v, t_kq_v, tat_v = "TT_HA_CD", None, None, None
        elif r < 0.28:          # đang chụp/đang đọc
            trang_thai, t_th_v, t_kq_v, tat_v = "TT_HA_TH", iso(t_th), None, None
        else:
            trang_thai, t_th_v, t_kq_v, tat_v = "TT_HA_KQ", iso(t_th), iso(t_kq), tat

        rows.append({
            "id_cdha": i,
            "ma_benh_nhan": rng.choice(benh_nhan),
            "ma_dv_cdha": ma_dv,
            "ma_modality": modality,
            "ma_bs_doc": rng.choice(bac_si),
            "ma_khoa_cd": rng.choice(khoa),
            "ma_trang_thai": trang_thai,
            "date_key_chi_dinh": int(ngay.strftime("%Y%m%d")),
            "date_key_tra_kq": int(t_kq.strftime("%Y%m%d")) if tat_v else None,
            "ma_phieu_cd": f"PCD-HA{i:06d}",
            "accession_number": f"ACC{ngay.strftime('%Y%m%d')}{i:04d}",
            "t_chi_dinh": iso(t_cd),
            "t_thuc_hien": t_th_v,
            "t_tra_kq": t_kq_v,
            "tat_phut": tat_v,
        })
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--end-date", default="2026-07-27", help="ngày cuối (ngày báo cáo)")
    ap.add_argument("--days", type=int, default=3)
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    rng = random.Random(a.seed)
    s3 = s3_client()

    benh_nhan = doc_dim(s3, "dim_benh_nhan", "ma_benh_nhan")
    bac_si = doc_dim(s3, "dim_nhan_vien", "ma_nhan_vien")
    khoa = doc_dim(s3, "dim_phong_ban", "ma_phong_ban")
    if not (benh_nhan and bac_si and khoa):
        sys.exit("FATAL: chưa đọc được dim nền (dim_benh_nhan/dim_nhan_vien/dim_phong_ban)")
    print(f"FK nền: {len(benh_nhan)} bệnh nhân · {len(bac_si)} nhân viên · {len(khoa)} khoa")

    end = date.fromisoformat(a.end_date)
    ngays = [end - timedelta(days=i) for i in range(a.days - 1, -1, -1)]

    bang: dict[str, list[dict]] = {
        "dim_nhom_xn": [
            {"ma_nhom_xn": m, "ten_nhom_xn": t, "tat_tieu_chuan_phut": s}
            for m, t, s in NHOM_XN],
        "dim_xet_nghiem": [
            {"ma_dv_xn": m, "ten_xn": t, "ma_nhom_xn": n,
             "don_vi": d, "ref_low": lo, "ref_high": hi}
            for m, t, n, d, lo, hi in XET_NGHIEM],
        "dim_nguong_critical": [
            {"ma_xn": m, "critical_low": lo, "critical_high": hi, "don_vi": d}
            for m, lo, hi, d in NGUONG_CRITICAL],
        "dim_nhom_dv_cdha": [
            {"ma_nhom_dv_cdha": m, "ten_nhom_dv_cdha": t} for m, t in NHOM_CDHA],
        "dim_dich_vu_cdha": [
            {"ma_dv_cdha": m, "ten_dv_cdha": t, "ma_modality": mo,
             "tat_tieu_chuan_phut": s}
            for m, t, mo, s in DICH_VU_CDHA],
        "dim_trang_thai_cls": [
            {"ma_trang_thai": m, "ten_trang_thai": t, "loai": l}
            for m, t, l in TRANG_THAI_CLS],
        "dim_time": [
            {"time_key": g * 100, "gio": g, "phut": 0, "khung_gio": k}
            for g, k in KHUNG_GIO],
    }

    xn, cdha = [], []
    for idx, ng in enumerate(ngays):
        xn += sinh_xn(rng, ng, benh_nhan, bac_si, khoa, idx * 1000)
        cdha += sinh_cdha(rng, ng, benh_nhan, bac_si, khoa, 500000 + idx * 1000)
    bang["fact_ket_qua_xn"] = xn
    bang["fact_cdha"] = cdha

    # PACS: 1 ảnh chụp / khung giờ / ngày, dung lượng tăng dần. Khoá GHÉP
    # (date_key, time_key) — silver tự sinh snapshot_key, bên gửi không cần gửi.
    pacs, dung = [], 7600.0
    for ng in ngays:
        for g, _ in KHUNG_GIO:
            dung += rng.uniform(40, 90)
            pacs.append({
                "date_key": int(ng.strftime("%Y%m%d")),
                "time_key": g * 100,
                "dung_luong_da_dung_gb": round(dung, 1),
                "tong_dung_luong_gb": 10000.0,
                "ty_le_su_dung": round(dung / 10000 * 100, 2),
            })
    bang["fact_pacs_storage"] = pacs

    loi = 0
    for t, rows in bang.items():
        if a.dry_run:
            print(f"  {t:24s} {len(rows):5d} dòng (dry-run)")
            continue
        res = post(t, rows)
        sil = res.get("silver", {})
        if res.get("status") != "ok" or sil.get("status") != "ok":
            loi += 1
            print(f"  {t:24s} {len(rows):5d} dòng → LỖI {res.get('code','')} "
                  f"{str(res.get('detail') or sil.get('detail') or sil.get('reason'))[:300]}")
        else:
            print(f"  {t:24s} {len(rows):5d} dòng → silver ok ({sil.get('rows')} dòng)")

    print()
    print(f"Ngày báo cáo (mới nhất): {ngays[-1]}")
    print("XONG." if loi == 0 else f"XONG NHƯNG CÓ {loi} BẢNG LỖI.")
    return 1 if loi else 0


if __name__ == "__main__":
    sys.exit(main())
