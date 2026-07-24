#!/usr/bin/env python3
"""Seed dữ liệu NỘI TRÚ & GIƯỜNG BỆNH (M02) khớp FK với bộ dim thật của M01.

Khác `mockdata_noitru.py` — script đó sinh FK theo pool riêng (`BN26xxxxxx`,
`PB001..PB013`, `NV0xxx`) nên KHÔNG join được với `hdos_silver` đang có
(BN001–BN050, NV001–NV015, PB001–PB007 do `kcb_spec.py` định nghĩa). Script này
lấy thẳng danh mục từ `kcb_spec` ⇒ mọi FK đều tra được sang dim.

Ingest ĐÚNG 5 bảng:
    dim_loai_su_kien_giuong · dim_trang_thai_dt · dim_giuong_benh
    fact_dieu_tri · fact_giuong_thay_doi
(Không đụng `dim_date` và `fact_giuong_hang_ngay_snapshot` — snapshot suy được từ
`fact_giuong_thay_doi`, thêm sau khi cần công suất giường theo NGÀY.)

╔══════════════════════════════════════════════════════════════════════════════╗
║ CÁCH SINH — vì sao dữ liệu "hợp lý"                                          ║
╚══════════════════════════════════════════════════════════════════════════════╝
Không random từng dòng rồi hy vọng khớp. Sinh theo TỪNG GIƯỜNG: mỗi giường là
một chuỗi [nằm → trống → nằm → ...] chạy từ đầu cửa sổ tới bây giờ. Nhờ vậy:

  * KHÔNG BAO GIỜ hai bệnh nhân nằm cùng một giường cùng lúc (bug kinh điển của
    seed random) — dashboard công suất giường mới tin được.
  * Công suất giường (BOR) hiện tại KHÔNG phải số ép tay: nó = LOS/(LOS+trống)
    ≈ 5,5/(5,5+1,6) ≈ 77%, rơi ra từ phân phối. Muốn khác thì chỉnh `--alos`.
  * `dim_giuong_benh.is_su_dung` suy từ chính các lượt chưa ra viện, không random
    độc lập ⇒ dim và fact không mâu thuẫn.
  * Một bệnh nhân không có hai lượt điều trị chồng thời gian (gán BN sau khi đã
    xếp giường, chỉ chọn người đang rảnh).

CẦU NỐI M01 → M02: các lượt khám hôm nay có `trang_thai_nhap_vien = true` được
đọc từ Trino, mỗi ca thành MỘT lượt điều trị nhập viện ngay sau `time_hoan_thanh`
và còn đang nằm. Trino không kết nối được thì bỏ qua phần này (in cảnh báo),
phần còn lại vẫn seed bình thường.

╔══════════════════════════════════════════════════════════════════════════════╗
║ CHẠY                                                                          ║
╚══════════════════════════════════════════════════════════════════════════════╝
    cd kafka-flink/hdos-serving

    ../.venv/bin/python tools/seed_noitru.py --dry-run          # xem trước
    ../.venv/bin/python tools/seed_noitru.py                    # bắn thật
    ../.venv/bin/python tools/seed_noitru.py --purge            # xoá seed cũ rồi bắn

PK sinh xác định (`--seed` cố định) ⇒ chạy lại là UPSERT ĐÈ theo khoá, không nhân
đôi. Nhưng số lượt mỗi lần chạy có thể lệch (mốc `now` đổi) nên dòng thừa của lần
trước vẫn nằm lại — dùng `--purge` khi muốn sạch hẳn. Xoá tay:

    DELETE FROM iceberg.hdos_silver.fact_dieu_tri        WHERE luot_dieu_tri_id  >= 900000;
    DELETE FROM iceberg.hdos_silver.fact_giuong_thay_doi WHERE thay_doi_giuong_id >= 770000;

Chỉ dùng stdlib (Trino gọi qua REST, không cần gói `trino`).
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from kcb_spec import PATIENTS, STAFF  # noqa: E402

# ── Danh mục giường theo khoa ────────────────────────────────────────────────
# PB006 "Khám bệnh" là phòng khám ngoại trú ⇒ không có giường nội trú.
# PB001 "Cấp cứu" có giường lưu bệnh (loại Hồi sức).
# Tổng 32 giường: đủ nhỏ để ~25 giường có người mà vẫn nằm trong 50 BN của dim.
WARD_BEDS: list[tuple[str, int]] = [
    ("PB001", 4),   # Cấp cứu
    ("PB002", 8),   # Sản khoa
    ("PB003", 6),   # Nhi khoa
    ("PB004", 4),   # Ung bướu
    ("PB005", 4),   # Tim mạch
    ("PB007", 6),   # Nội tổng hợp
]
WARDS = [w for w, _ in WARD_BEDS]

# Danh mục trạng thái điều trị. `fact_dieu_tri.trang_thai` là FK int sang bảng này
# (silver khai int32). Id phải khớp đúng — sai chỗ này là join rỗng.
#
# Ràng buộc nghiệp vụ: đã ra viện thì CHỈ có thể là Xuất viện; còn nằm mới chia
# Đang điều trị / Nguy kịch. `gen_facts` áp đúng ràng buộc này.
TT_XUAT_VIEN, TT_DANG_DT, TT_NGUY_KICH = 0, 1, 2
TRANG_THAI_DT: list[tuple[int, str]] = [
    (TT_XUAT_VIEN, "Xuất viện"),
    (TT_DANG_DT, "Đang điều trị"),
    (TT_NGUY_KICH, "Nguy kịch"),
]

LOAI_SU_KIEN_GIUONG: list[tuple[int, str]] = [
    (1, "Gán giường"),
    (2, "Đổi giường"),
    (3, "Giải phóng giường"),
]
SK_GAN, SK_DOI, SK_GIAI_PHONG = 1, 2, 3

LY_DO_DOI = ["Chuyển buồng theo yêu cầu", "Nâng hạng giường dịch vụ",
             "Cách ly theo dõi", "Chuyển sang giường hồi sức"]

# Mã PK khởi điểm — trùng dải với `mockdata_noitru.py` CÓ CHỦ Ý: hai bộ mock loại
# trừ nhau, dùng chung dải để một câu DELETE dọn được cả hai.
LUOT_BASE = 900000
EVENT_BASE = 770000

MAX_LOS_DAYS = 21.0


def _iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


def _days(a: datetime, b: datetime) -> float:
    return round((b - a).total_seconds() / 86400, 2)


# ── Dimensions ───────────────────────────────────────────────────────────────

def build_beds() -> list[dict]:
    """G001.. đánh liên tục theo thứ tự khoa; 4 giường/buồng.

    Số buồng mang số khoa (PB002 → P201, P202) để nhìn mã buồng là biết khoa —
    `dim_giuong_benh` KHÔNG có cột `ma_phong_ban`, khoa của giường chỉ hiện diện
    qua `fact_giuong_thay_doi.ma_phong_ban`.
    """
    beds: list[dict] = []
    i = 0
    for ward, n in WARD_BEDS:
        so_khoa = int(ward[2:])
        for k in range(n):
            i += 1
            beds.append({
                "ma": f"G{i:03d}",
                "buong": f"P{so_khoa}{k // 4 + 1:02d}",
                "ward": ward,
                # Cấp cứu toàn giường hồi sức; các khoa khác cứ 4 giường có 1 dịch vụ.
                "loai": "Hồi sức" if ward == "PB001" else ("Dịch vụ" if k % 4 == 3 else "Thường"),
            })
    return beds


def gen_dim_giuong_benh(beds: list[dict], dang_nam: set[str]) -> list[dict]:
    return [{
        "ma_giuong_benh": b["ma"],
        "ma_buong": b["buong"],
        "loai_giuong": b["loai"],
        "is_su_dung": 1 if b["ma"] in dang_nam else 0,
    } for b in beds]


def gen_dim_trang_thai_dt() -> list[dict]:
    return [{"trang_thai_dt_id": i, "ten_trang_thai_dt": ten} for i, ten in TRANG_THAI_DT]


def gen_dim_loai_su_kien_giuong() -> list[dict]:
    return [{"loai_su_kien_giuong_id": i, "ten_loai_su_kien_giuong": ten}
            for i, ten in LOAI_SU_KIEN_GIUONG]


# ── Sinh lượt nằm giường ─────────────────────────────────────────────────────

def gen_stays(rng: random.Random, beds: list[dict], now: datetime, days: int,
              alos: float, reserved: dict[str, datetime]) -> list[dict]:
    """Mỗi giường một chuỗi [nằm → trống → nằm …] tới `now`. Trả list lượt nằm.

    `reserved[ma_giuong] = mốc` ⇒ giường đó phải TRỐNG từ `mốc` trở đi (đã giữ cho
    một ca nhập viện từ M01), nên chuỗi sinh ra bị cắt trước mốc.
    """
    window_start = now - timedelta(days=days)
    stays: list[dict] = []

    for bed in beds:
        limit = reserved.get(bed["ma"], now)
        # Lệch pha ngẫu nhiên: một số giường đã có người nằm từ TRƯỚC cửa sổ, không
        # phải cả 32 giường cùng nhận bệnh vào ngày đầu tiên.
        t = window_start - timedelta(days=rng.uniform(0, 6))
        while t < limit:
            los = min(MAX_LOS_DAYS, max(1.0, rng.gauss(alos, alos * 0.55)))
            end = t + timedelta(days=los)
            if end >= limit:
                if bed["ma"] in reserved:
                    # Phải nhường giường: cho ra viện trước mốc giữ chỗ vài tiếng.
                    end = limit - timedelta(hours=rng.uniform(1, 8))
                    if end > t:
                        stays.append({"bed": bed, "start": t, "end": end})
                else:
                    stays.append({"bed": bed, "start": t, "end": None})   # đang nằm
                break
            stays.append({"bed": bed, "start": t, "end": end})
            # Giường trống giữa 2 ca. Trung bình ~2,1 ngày so với ALOS 5,5 ⇒ công
            # suất giường rơi vào ~72%, còn chỗ trống để đổi giường và nhận ca mới.
            t = end + timedelta(days=rng.uniform(0.3, 4.0))

    # Bỏ các lượt kết thúc trước cửa sổ — ngoài tầm mọi báo cáo, giữ lại chỉ tổ nặng.
    return [s for s in stays if (s["end"] or now) >= window_start]


def apply_transfers(rng: random.Random, stays: list[dict], beds: list[dict],
                    now: datetime, rate: float) -> None:
    """Cho ~`rate` số lượt đổi giường giữa chừng ⇒ dim_loai_su_kien_giuong id=2 có dữ liệu.

    Đổi giường = cắt đôi lượt nằm, nửa sau chuyển sang giường khác phải TRỐNG suốt
    nửa sau đó — kiểm tra thật trên lịch của giường đích, không thì lại sinh ra
    cảnh hai người một giường. Ưu tiên giường CÙNG KHOA (đổi buồng); hết chỗ mới
    sang khoa khác (chuyển khoa) — khi đó khoa của lượt điều trị là khoa của chặng
    CUỐI, đúng nghiệp vụ "bệnh nhân hiện đang nằm ở khoa nào".
    """
    lich: dict[str, list[tuple[datetime, datetime]]] = {b["ma"]: [] for b in beds}
    for s in stays:
        lich[s["bed"]["ma"]].append((s["start"], s["end"] or now))

    for s in stays:
        s["segs"] = [{"bed": s["bed"], "start": s["start"], "end": s["end"], "loai": SK_GAN}]
        het = s["end"] or now
        if (het - s["start"]) < timedelta(days=3) or rng.random() >= rate:
            continue

        cat = s["start"] + (het - s["start"]) * rng.uniform(0.35, 0.65)
        cung_khoa = [b for b in beds if b["ward"] == s["bed"]["ward"] and b["ma"] != s["bed"]["ma"]]
        khac_khoa = [b for b in beds if b["ward"] != s["bed"]["ward"]]
        rng.shuffle(cung_khoa)
        rng.shuffle(khac_khoa)
        for dich in cung_khoa + khac_khoa:
            if any(a < het and cat < b for a, b in lich[dich["ma"]]):
                continue                                  # giường đích bận
            # Cập nhật lịch: giường cũ nhả nửa sau, giường mới nhận.
            lich[s["bed"]["ma"]].remove((s["start"], het))
            lich[s["bed"]["ma"]].append((s["start"], cat))
            lich[dich["ma"]].append((cat, het))
            s["segs"] = [
                {"bed": s["bed"], "start": s["start"], "end": cat, "loai": SK_GAN},
                {"bed": dich, "start": cat, "end": s["end"], "loai": SK_DOI,
                 "reason": (rng.choice(LY_DO_DOI) if dich["ward"] == s["bed"]["ward"]
                            else f"Chuyển khoa {dich['ward']}")},
            ]
            break


def assign_people(rng: random.Random, stays: list[dict], now: datetime) -> None:
    """Gán bệnh nhân + bác sĩ điều trị cho từng lượt (đã cố định ở lượt nối từ M01).

    Bệnh nhân: chỉ chọn người KHÔNG đang nằm ở lượt khác, ưu tiên người rảnh lâu
    nhất ⇒ không ai có hai lượt điều trị chồng thời gian.
    Bác sĩ: mỗi khoa một nhóm bác sĩ cố định (chia đều NV001–NV015) — bác sĩ khoa
    Nhi không tự dưng điều trị bệnh nhân Sản.
    """
    ranh: dict[str, datetime] = {ma: datetime.min for ma, _ in PATIENTS}
    for s in stays:                       # lượt nối từ M01 đã có sẵn bệnh nhân
        if s.get("ma_bn"):
            ranh[s["ma_bn"]] = s["end"] or datetime.max

    bs_khoa = {w: [STAFF[(i * len(STAFF) // len(WARDS) + k) % len(STAFF)][0] for k in range(3)]
               for i, w in enumerate(WARDS)}

    for s in sorted((s for s in stays if not s.get("ma_bn")), key=lambda x: x["start"]):
        rong = [ma for ma, t in ranh.items() if t <= s["start"]]
        if not rong:
            raise SystemExit("Hết bệnh nhân rảnh — giảm --beds hoặc bổ sung dim_benh_nhan")
        ma_bn = min(rong, key=lambda ma: ranh[ma])
        s["ma_bn"] = ma_bn
        ranh[ma_bn] = s["end"] or datetime.max

    for s in stays:
        s.setdefault("ma_bs", rng.choice(bs_khoa[s["segs"][-1]["bed"]["ward"]]))


# ── Facts ────────────────────────────────────────────────────────────────────

def gen_facts(stays: list[dict], now: datetime) -> tuple[list[dict], list[dict]]:
    """fact_dieu_tri (1 dòng / lượt nằm viện) + fact_giuong_thay_doi (1 dòng / sự kiện)."""
    dieu_tri: list[dict] = []
    su_kien: list[dict] = []
    eid = EVENT_BASE

    for k, s in enumerate(sorted(stays, key=lambda x: x["start"]), start=1):
        het = s["end"] or now
        cuoi = s["segs"][-1]
        dieu_tri.append({
            "luot_dieu_tri_id": LUOT_BASE + k,
            "ma_benh_nhan": s["ma_bn"],
            "ma_phong_ban": cuoi["bed"]["ward"],       # khoa ĐANG nằm (sau chuyển khoa)
            "ma_bac_si_dt": s["ma_bs"],
            "ma_giuong_benh": cuoi["bed"]["ma"],       # giường HIỆN TẠI = chặng cuối
            "time_nhap_vien_dt": _iso(s["start"]),
            # Đã ra viện -> Xuất viện. Còn nằm: ~1/3 (id % 3 == 0) là Nguy kịch,
            # còn lại Đang điều trị. Quy tắc theo id để khớp với dữ liệu đã seed
            # trên kho (UPDATE ... WHERE luot_dieu_tri_id % 3 = 0).
            "trang_thai": (
                TT_XUAT_VIEN if s["end"] is not None
                else TT_NGUY_KICH if (LUOT_BASE + k) % 3 == 0
                else TT_DANG_DT
            ),
            "time_ra_vien": None if s["end"] is None else _iso(s["end"]),
            "so_ngay_dt": _days(s["start"], het),
        })

        for seg in s["segs"]:
            eid += 1
            seg_het = seg["end"] or now
            su_kien.append({
                "thay_doi_giuong_id": eid,
                "luot_dieu_tri_id": LUOT_BASE + k,
                "ma_benh_nhan": s["ma_bn"],
                "loai_su_kien_giuong_id": seg["loai"],
                "ma_phong_ban": seg["bed"]["ward"],
                "ma_giuong_benh": seg["bed"]["ma"],
                "time_bat_dau_nam": _iso(seg["start"]),
                # NULL = đang nằm giường này (chặng cuối của lượt chưa ra viện).
                "time_ket_thuc_nam": None if seg["end"] is None else _iso(seg["end"]),
                "so_ngay_dt": _days(seg["start"], seg_het),
                "reason": seg.get("reason"),
            })

        # Sự kiện Giải phóng khi đã ra viện. so_ngay_dt = 0 nên KHÔNG làm sai tổng
        # ngày-giường khi cộng cả bảng.
        if s["end"] is not None:
            eid += 1
            su_kien.append({
                "thay_doi_giuong_id": eid,
                "luot_dieu_tri_id": LUOT_BASE + k,
                "ma_benh_nhan": s["ma_bn"],
                "loai_su_kien_giuong_id": SK_GIAI_PHONG,
                "ma_phong_ban": cuoi["bed"]["ward"],
                "ma_giuong_benh": cuoi["bed"]["ma"],
                "time_bat_dau_nam": _iso(s["end"]),
                "time_ket_thuc_nam": _iso(s["end"]),
                "so_ngay_dt": 0,
                "reason": "Ra viện",
            })
    return dieu_tri, su_kien


# ── Trino REST (chỉ stdlib) ──────────────────────────────────────────────────

def trino_query(host: str, port: int, user: str, sql: str, timeout: int = 60) -> list[list]:
    req = urllib.request.Request(f"http://{host}:{port}/v1/statement", data=sql.encode(),
                                 method="POST", headers={"X-Trino-User": user})
    res = json.loads(urllib.request.urlopen(req, timeout=timeout).read())
    rows: list[list] = []
    while True:
        rows += res.get("data") or []
        nxt = res.get("nextUri")
        if not nxt:
            break
        res = json.loads(urllib.request.urlopen(nxt, timeout=timeout).read())
    if res.get("error"):
        raise RuntimeError(res["error"].get("message", "lỗi Trino"))
    return rows


def doc_nhap_vien_m01(args, now: datetime) -> list[dict]:
    """Các lượt khám HÔM NAY có `trang_thai_nhap_vien` ⇒ mỗi ca một lượt điều trị."""
    sql = ("SELECT benh_nhan_ma, ma_phong_ban, time_hoan_thanh "
           "FROM iceberg.hdos_silver.fact_kham_chua_benh "
           "WHERE trang_thai_nhap_vien AND date(time_dang_ky_kham) = current_date")
    try:
        rows = trino_query(args.trino_host, args.trino_port, args.trino_user, sql)
    except (urllib.error.URLError, RuntimeError, OSError) as e:
        print(f"  ! không đọc được ca nhập viện từ M01 ({e}) — bỏ qua phần nối M01→M02")
        return []
    ra = []
    for ma_bn, ward, xong in rows:
        t = datetime.fromisoformat(xong) if xong else now - timedelta(minutes=45)
        ra.append({"ma_bn": ma_bn, "ward_kham": ward,
                   "nhap_vien": min(now - timedelta(minutes=5), t + timedelta(minutes=25))})
    return ra


def purge(args) -> None:
    for sql in (f"DELETE FROM iceberg.hdos_silver.fact_dieu_tri WHERE luot_dieu_tri_id >= {LUOT_BASE}",
                f"DELETE FROM iceberg.hdos_silver.fact_giuong_thay_doi WHERE thay_doi_giuong_id >= {EVENT_BASE}"):
        try:
            trino_query(args.trino_host, args.trino_port, args.trino_user, sql)
            print(f"  ✓ purge: {sql.split('FROM')[1].split('WHERE')[0].strip()}")
        except RuntimeError as e:
            # Bảng chưa tồn tại ở lần seed đầu tiên — không phải lỗi.
            print(f"  · bỏ qua purge ({str(e)[:80]})")


# ── Gọi API ingest ───────────────────────────────────────────────────────────

def post(base_url: str, table: str, rows: list[dict], api_key: str | None, timeout: int) -> dict:
    url = f"{base_url.rstrip('/')}/api/v1/ingest/{table}"
    body = json.dumps({"rows": rows, "source": "seed-noitru"}, ensure_ascii=False).encode()
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Content-Type", "application/json")
    if api_key:
        req.add_header("X-API-Key", api_key)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{table}: HTTP {e.code} — {e.read().decode('utf-8', 'replace')[:600]}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"{table}: không kết nối được {url} — {e.reason}") from e


# ── Tóm tắt để đối chiếu dashboard ───────────────────────────────────────────

def summary(beds, stays, dieu_tri, su_kien, now, days) -> str:
    dang = [s for s in stays if s["end"] is None]
    giuong_ban = {s["segs"][-1]["bed"]["ma"] for s in dang}
    ra_vien = [s for s in stays if s["end"] is not None]
    alos = sum(_days(s["start"], s["end"]) for s in ra_vien) / max(1, len(ra_vien))
    ngay_giuong = sum(_days(seg["start"], seg["end"] or now) for s in stays for seg in s["segs"])
    doi = sum(1 for e in su_kien if e["loai_su_kien_giuong_id"] == SK_DOI)
    tt = {i: 0 for i, _ in TRANG_THAI_DT}
    for r in dieu_tri:
        tt[r["trang_thai"]] += 1

    lines = [
        f"── Nội trú {days} ngày gần nhất · {len(beds)} giường / {len(WARD_BEDS)} khoa",
        f"     Lượt điều trị            {len(dieu_tri):>4}   "
        f"(Xuất viện {tt[TT_XUAT_VIEN]}, Đang điều trị {tt[TT_DANG_DT]}, Nguy kịch {tt[TT_NGUY_KICH]})",
        f"     Sự kiện giường           {len(su_kien):>4}   (đổi giường {doi})",
        f"     Công suất giường HIỆN TẠI {len(giuong_ban):>3}/{len(beds)} = {len(giuong_ban) / len(beds):.0%}",
        f"     ALOS (ca đã ra viện)      {alos:>6.2f} ngày",
        f"     BOR cả kỳ                 {ngay_giuong / (len(beds) * days):>6.0%}"
        f"   ({ngay_giuong:.0f} ngày-giường)",
    ]
    theo_khoa: dict[str, int] = {}
    for s in dang:
        w = s["segs"][-1]["bed"]["ward"]
        theo_khoa[w] = theo_khoa.get(w, 0) + 1
    lines.append("     Đang nằm theo khoa: " +
                 " · ".join(f"{w} {theo_khoa.get(w, 0)}/{n}" for w, n in WARD_BEDS))
    return "\n".join(lines)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--base-url", default="http://192.168.100.60:8000")
    p.add_argument("--days", type=int, default=45, help="Độ dài cửa sổ lịch sử (ngày)")
    p.add_argument("--alos", type=float, default=5.5, help="Số ngày nằm viện trung bình")
    p.add_argument("--transfer-rate", type=float, default=0.12, help="Tỉ lệ lượt có đổi giường")
    p.add_argument("--seed", type=int, default=2026)
    p.add_argument("--purge", action="store_true", help="Xoá seed cũ (>= dải PK) trước khi bắn")
    p.add_argument("--no-link-m01", action="store_true",
                   help="Không nối các ca trang_thai_nhap_vien của M01 sang nội trú")
    p.add_argument("--trino-host", default="192.168.100.60")
    p.add_argument("--trino-port", type=int, default=8080)
    p.add_argument("--trino-user", default="hdos")
    p.add_argument("--api-key", default=None)
    p.add_argument("--timeout", type=int, default=120)
    p.add_argument("--dry-run", action="store_true", help="Chỉ in ra, không gọi API")
    args = p.parse_args()

    rng = random.Random(args.seed)
    now = datetime.now().replace(microsecond=0)
    beds = build_beds()

    # 1. Giữ chỗ cho các ca nhập viện từ M01 (mỗi ca một giường trong khoa hợp lý).
    nhap_vien = [] if args.no_link_m01 else doc_nhap_vien_m01(args, now)
    reserved: dict[str, datetime] = {}
    linked: list[dict] = []
    for ca in nhap_vien:
        # Khám ở khoa có giường thì nằm luôn khoa đó; khám ở PB006 (Khám bệnh) thì
        # chuyển sang một khoa lâm sàng.
        ward = ca["ward_kham"] if ca["ward_kham"] in WARDS else rng.choice(WARDS[1:])
        trong = [b for b in beds if b["ward"] == ward and b["ma"] not in reserved]
        if not trong:      # khoa đó hết giường → tràn sang khoa khác còn chỗ
            trong = [b for b in beds if b["ma"] not in reserved]
        if not trong:
            print(f"  ! hết giường, bỏ ca nhập viện {ca['ma_bn']}")
            continue
        bed = rng.choice(trong)
        reserved[bed["ma"]] = ca["nhap_vien"]
        linked.append({"bed": bed, "start": ca["nhap_vien"], "end": None, "ma_bn": ca["ma_bn"]})

    # 2. Sinh nền lịch sử quanh các chỗ đã giữ, rồi đổi giường + gán người.
    stays = gen_stays(rng, beds, now, args.days, args.alos, reserved) + linked
    apply_transfers(rng, stays, beds, now, args.transfer_rate)
    assign_people(rng, stays, now)

    dieu_tri, su_kien = gen_facts(stays, now)
    dang_nam = {s["segs"][-1]["bed"]["ma"] for s in stays if s["end"] is None}

    tables = [
        ("dim_loai_su_kien_giuong", gen_dim_loai_su_kien_giuong()),
        ("dim_trang_thai_dt", gen_dim_trang_thai_dt()),
        ("dim_giuong_benh", gen_dim_giuong_benh(beds, dang_nam)),
        ("fact_dieu_tri", dieu_tri),               # DIM trước, FACT sau (FK)
        ("fact_giuong_thay_doi", su_kien),
    ]

    print(f"[seed-noitru] nối M01: {len(linked)} ca nhập viện hôm nay")
    print(summary(beds, stays, dieu_tri, su_kien, now, args.days))

    if args.dry_run:
        for table, rows in tables:
            print(f"\n{table}: {len(rows)} dòng")
            for r in rows[:2]:
                print("   " + json.dumps(r, ensure_ascii=False))
            if len(rows) > 2:
                print(f"   ... còn {len(rows) - 2} dòng")
        print("\n(dry-run — chưa gọi API)")
        return 0

    if args.purge:
        purge(args)

    try:
        for table, rows in tables:
            r = post(args.base_url, table, rows, args.api_key, args.timeout)
            print(f"  ✓ {table:<24} {r.get('rows', len(rows)):>4} dòng · "
                  f"silver={r.get('silver', {}).get('status')}")
    except RuntimeError as e:
        print(f"✗ {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
