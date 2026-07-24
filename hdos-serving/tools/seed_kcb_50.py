#!/usr/bin/env python3
"""Seed ĐÚNG 50 lượt khám/ngày cho datamart Khám chữa bệnh (M01).

Khác `mockdata.py` (đổ nền nhiều ngày, phân bố ngẫu nhiên) và `simulator.py`
(vòng lặp giả realtime): script này sinh một BỘ CỐ ĐỊNH, phân bố trạng thái được
đặt sẵn để dashboard M01 hiện đúng các con số trong spec — Chờ khám TB 62',
Chờ tối đa 71', 3 ca cấp cứu (2 ca chưa phân công), biểu đồ Dòng chảy bệnh nhân
đủ tầng, biểu đồ Xét nghiệm đủ 5 trạng thái.

Cùng `--seed` + cùng ngày ⇒ cùng `so_kham_benh_id` ⇒ silver UPSERT theo PK, chạy
lại là GHI ĐÈ chứ không nhân đôi.

╔══════════════════════════════════════════════════════════════════════════════╗
║ CHẠY                                                                          ║
╚══════════════════════════════════════════════════════════════════════════════╝
    cd kafka-flink/hdos-serving

    # Xem trước + kiểm tra ràng buộc, KHÔNG gọi API:
    ../.venv/bin/python tools/seed_kcb_50.py --dry-run

    # Xuất SQL INSERT + CSV ra thư mục (không cần API):
    ../.venv/bin/python tools/seed_kcb_50.py --dry-run --out-dir tools/seed_out

    # Bắn thật cho hôm nay + hôm qua:
    ../.venv/bin/python tools/seed_kcb_50.py \
        --base-url http://192.168.100.60:8000 --days 2026-07-24,2026-07-23

    # Xoá sạch dữ liệu fact của các ngày đó trước khi seed (cần gói `trino`):
    ../.venv/bin/python tools/seed_kcb_50.py --base-url ... --days ... --purge

LƯU Ý CON SỐ TRÔI: card "Chờ khám TB / Chờ tối đa" đo từ lúc đăng ký tới BÂY GIỜ
(xem kcb_spec.py). Seed xong 10 phút thì 62' thành 72'. Chạy lại script để neo lại.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import sys
import urllib.error
import urllib.request
from datetime import date, datetime, time, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from kcb_spec import (  # noqa: E402
    DEPTS, EMERGENCY_DEPT, FACT_COLS, KT_CHO, KT_DANG_KHAM, KT_XONG,
    NON_EMERGENCY_DEPTS, PATIENTS, STAFF, TRANG_THAI_KHAM, TRANG_THAI_XN,
    TT_CHUA_UNG, TT_DA_TT, TT_DA_UNG, TT_THANH_TOAN, WAIT_SERVED, WAIT_WAITING,
    XN_CHO, XN_DANG_CHAY, XN_DUYET, XN_KHONG, XN_LAY_MAU, XN_TRA_KQ,
    YL_CHUA, YL_DA_RA, YL_DA_XUAT, build_timeline, check_timeline, day_floor, empty_times,
)

TOTAL = 50
CLOSE_HOUR = time(17, 30)   # giờ đóng phòng khám — mốc quy chiếu cho ngày quá khứ

# ── Luật (e): phân bổ 50 lượt. Mỗi phần tử = (số lượt, trạng thái khám, trạng thái XN)
#
# Ràng buộc chéo giữa hai trạng thái, KHÔNG được đảo tuỳ tiện:
#   • KT01 chưa vào khám ⇒ chưa chỉ định CLS ⇒ chỉ XN06 (không có XN).
#   • KT02 đang khám     ⇒ xét nghiệm còn DỞ  ⇒ XN01..XN03, hoặc XN06 nếu không CLS.
#   • KT03 đã xong       ⇒ xét nghiệm phải XONG ⇒ XN04/XN05, hoặc XN06.
# Đủ 5 trạng thái XN có mặt để biểu đồ Xét nghiệm phân tầng như ảnh Dashboard.
MIX: list[tuple[int, int, int]] = [
    (16, KT_CHO, XN_KHONG),          # gồm 2 ca cấp cứu chưa phân công (2 slot đầu)
    (4, KT_DANG_KHAM, XN_CHO),
    (4, KT_DANG_KHAM, XN_LAY_MAU),
    (4, KT_DANG_KHAM, XN_DANG_CHAY),
    (2, KT_DANG_KHAM, XN_KHONG),
    (7, KT_XONG, XN_TRA_KQ),
    (9, KT_XONG, XN_DUYET),          # slot đầu là ca cấp cứu ĐÃ phân công, đã xong
    (4, KT_XONG, XN_KHONG),
]
assert sum(n for n, _, _ in MIX) == TOTAL

N_CAP_CUU_CHUA_PHAN_CONG = 2   # luật (c): đẩy vào bảng "Ca cấp cứu chưa phân công"
N_NHAP_VIEN = 6                # số lượt KT03 dẫn tới nhập viện (cột mốc "Nhập viện")


def _slots() -> list[tuple[int, int]]:
    """Bung MIX thành 50 slot (trang_thai_kham, trang_thai_xn) theo đúng thứ tự."""
    return [(kham, xn) for n, kham, xn in MIX for _ in range(n)]


def _spread(lo: float, hi: float, n: int) -> list[int]:
    """n mốc phút cách đều trong [lo, hi] — để các lượt không dồn cục một giờ."""
    if n == 1:
        return [round(lo)]
    step = (hi - lo) / (n - 1)
    return [round(lo + step * i) for i in range(n)]


def build_day(ngay: date, now: datetime, seed: int) -> list[dict]:
    """Sinh đúng 50 dòng fact cho một ngày."""
    rng = random.Random(seed * 100003 + ngay.toordinal())

    # Mốc quy chiếu: hôm nay đo tới BÂY GIỜ (để card KPI khớp), ngày quá khứ đo
    # tới giờ đóng phòng khám.
    hom_nay = ngay == now.date()
    end_ref = now if hom_nay else datetime.combine(ngay, CLOSE_HOUR)
    floor = day_floor(ngay)
    span = max(60, int((end_ref - floor).total_seconds() // 60))

    # Các lượt ĐÃ XONG được rải ngược từ end_ref bao xa. Ngày đã đóng cửa thì trải
    # gần hết ca làm việc; HÔM NAY chỉ có `span` phút đã trôi qua (chạy lúc 8h sáng
    # là span ≈ 3 tiếng) nên phải rải hẹp lại, không thì chuỗi bị nén còn vài phút.
    lui_toi_da = min(600, span * 0.8) if not hom_nay else min(300, max(40, span * 0.45))

    slots = _slots()
    # Bệnh nhân: 50 lượt / 50 bệnh nhân, xáo theo ngày để hai ngày không trùng slot.
    benh_nhan = PATIENTS[:]
    rng.shuffle(benh_nhan)

    idx_cho = [i for i, (k, _) in enumerate(slots) if k == KT_CHO]
    idx_dang = [i for i, (k, _) in enumerate(slots) if k == KT_DANG_KHAM]
    idx_xong = [i for i, (k, _) in enumerate(slots) if k == KT_XONG]

    # Neo mốc CUỐI CÙNG mỗi lượt đã đi tới (xem docstring build_timeline). Neo ở
    # cuối chứ không ở đăng ký ⇒ không lượt nào có mốc rơi sau `end_ref`.
    anchor: dict[int, datetime] = {}
    for i, w in zip(idx_cho, WAIT_WAITING, strict=True):
        # Đang chờ: mốc cuối CHÍNH LÀ đăng ký ⇒ chờ tới bây giờ đúng bằng w phút.
        anchor[i] = end_ref - timedelta(minutes=w)
    for i, b in zip(idx_dang, _spread(10, min(95, span * 0.5), len(idx_dang)), strict=True):
        anchor[i] = end_ref - timedelta(minutes=b)
    for i, h in zip(idx_xong, _spread(8, lui_toi_da, len(idx_xong)), strict=True):
        anchor[i] = end_ref - timedelta(minutes=h)

    wait_served = iter(WAIT_SERVED)
    # Ca cấp cứu ĐÃ phân công: slot KT03/XN05 đầu tiên (đã khám xong, có nhập viện).
    i_cc_xong = idx_xong[[slots[i][1] for i in idx_xong].index(XN_DUYET)]
    # 2 ca chờ lâu nhất trong nhóm KT01 làm ca cấp cứu CHƯA phân công → đứng đầu bảng.
    idx_cc_cho = idx_cho[:N_CAP_CUU_CHUA_PHAN_CONG]
    # Nhập viện: chọn trong nhóm đã khám xong, luôn có ca cấp cứu.
    idx_nhap_vien = {i_cc_xong, *rng.sample([i for i in idx_xong if i != i_cc_xong], N_NHAP_VIEN - 1)}

    rows: list[dict] = []
    for i, (kham, xn) in enumerate(slots):
        ma_bn, ten_bn = benh_nhan[i]
        cap_cuu = i in idx_cc_cho or i == i_cc_xong
        chua_phan_cong = i in idx_cc_cho

        wait = WAIT_WAITING[idx_cho.index(i)] if kham == KT_CHO else next(wait_served)
        times = build_timeline(
            rng, trang_thai_kham=kham, trang_thai_xn=xn,
            wait=wait, anchor=anchor[i], floor=floor,
        )

        if kham == KT_CHO:
            tt_tt, ylenh = TT_CHUA_UNG, YL_CHUA
        elif kham == KT_DANG_KHAM:
            tt_tt, ylenh = TT_DA_UNG, YL_CHUA
        else:
            tt_tt, ylenh = TT_DA_TT, YL_DA_XUAT if xn != XN_TRA_KQ else YL_DA_RA

        row = empty_times()
        row.update({
            "so_kham_benh_id": f"SK{ngay:%Y%m%d}-{i + 1:03d}",
            "benh_nhan_ma": ma_bn,
            "benh_nhan_ten": ten_bn,
            # Luật (c): chưa phân công ⇒ chưa có bác sĩ. Các lượt còn lại đã có
            # bác sĩ ngay từ khi phân buồng, kể cả khi còn đang chờ gọi vào.
            "ma_nhan_vien": None if chua_phan_cong else STAFF[i % len(STAFF)][0],
            "ma_phong_ban": EMERGENCY_DEPT if cap_cuu else rng.choice(NON_EMERGENCY_DEPTS),
            "trang_thai_kham_id": kham,
            "trang_thai_xn_id": xn,
            "ma_tt_thanh_toan": tt_tt,
            "trang_thai_ylenh_thuoc": ylenh,
            "is_ca_cap_cuu": cap_cuu,
            "is_phan_cong_KCB": not chua_phan_cong,
            "trang_thai_nhap_vien": i in idx_nhap_vien,
            **times,
        })
        rows.append(row)

    errs = [(r["so_kham_benh_id"], e) for r in rows for e in check_timeline(r)]
    if errs:
        raise SystemExit("Dữ liệu sinh ra vi phạm ràng buộc:\n" +
                         "\n".join(f"  {sk}: {e}" for sk, e in errs))
    return rows


# ── Bảng DIMENSION (master, không phụ thuộc ngày) ─────────────────────────────
# Mã chữ theo spec (KT01/XN01/TT01) đi kèm dưới dạng cột phụ: raw giữ lại
# (extra="allow"), silver bỏ qua vì khoá thật là cột *_id kiểu INT.

def dim_rows() -> dict[str, list[dict]]:
    return {
        "dim_phong_ban": [
            {"ma_phong_ban": ma, "ten_phong_ban": ten} for ma, ten in DEPTS],
        "dim_benh_nhan": [
            {"ma_benh_nhan": ma, "ten_benh_nhan": ten} for ma, ten in PATIENTS],
        "dim_nhan_vien": [
            {"ma_nhan_vien": ma, "ten_nhan_vien": ten, "vai_tro": "Bác sĩ"}
            for ma, ten in STAFF],
        "dim_trang_thai_kham": [
            {"trang_thai_kham_id": i, "ma_trang_thai_kham": ma, "trang_thai_kham_desc": desc}
            for i, ma, desc in TRANG_THAI_KHAM],
        "dim_trang_thai_xn": [
            {"trang_thai_xn_id": i, "ma_trang_thai_xn": ma, "trang_thai_xn_desc": desc}
            for i, ma, desc in TRANG_THAI_XN],
        "dim_tt_thanh_toan": [
            {"ma_tt_thanh_toan": i, "ma_tt_thanh_toan_code": ma, "ma_thanh_toan_decs": desc}
            for i, ma, desc in TT_THANH_TOAN],
    }


# ── Xuất file ─────────────────────────────────────────────────────────────────

def _sql_lit(v) -> str:
    if v is None:
        return "NULL"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    return "'" + str(v).replace("'", "''") + "'"


def _sql_insert(schema: str, table: str, cols: list[str], rows: list[dict]) -> str:
    head = f"INSERT INTO {schema}.{table}\n    ({', '.join(cols)})\nVALUES\n"
    vals = ",\n".join("    (" + ", ".join(_sql_lit(r.get(c)) for c in cols) + ")" for r in rows)
    return head + vals + ";\n"


def write_outputs(out_dir: Path, schema: str, dims: dict[str, list[dict]],
                  facts: dict[date, list[dict]]) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    for table, rows in dims.items():
        cols = list(rows[0])
        p = out_dir / f"{table}.csv"
        with p.open("w", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=cols)
            w.writeheader()
            w.writerows(rows)
        written.append(p)

    for ngay, rows in facts.items():
        p = out_dir / f"fact_kham_chua_benh_{ngay:%Y%m%d}.csv"
        with p.open("w", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=FACT_COLS)
            w.writeheader()
            w.writerows({c: r.get(c) for c in FACT_COLS} for r in rows)
        written.append(p)

    sql = [
        "-- ============================================================================",
        "-- HDOS · Datamart Khám chữa bệnh (M01) — seed 50 bản ghi/ngày",
        f"-- Sinh bởi tools/seed_kcb_50.py · ngày: {', '.join(f'{d:%Y-%m-%d}' for d in facts)}",
        "--",
        "-- Khoá trạng thái trong kho là INT (KT01→1, XN03→3, TT02→2) vì silver khai",
        "-- các cột *_id kiểu integer; mã chữ chỉ là nhãn, xem cột *_code dưới đây.",
        "-- ============================================================================",
        "",
        "-- ─────────────────────────── SEED DIMENSION ───────────────────────────",
        "",
    ]
    for table, rows in dims.items():
        sql.append(_sql_insert(schema, table, list(rows[0]), rows))
    sql += ["", "-- ───────────────────────────── SEED FACT ──────────────────────────────", ""]
    for ngay, rows in facts.items():
        sql.append(f"-- {len(rows)} lượt khám ngày {ngay:%d/%m/%Y}")
        sql.append(_sql_insert(schema, "fact_kham_chua_benh", FACT_COLS, rows))

    p = out_dir / "hdos_kcb_seed.sql"
    p.write_text("\n".join(sql), encoding="utf-8")
    written.append(p)
    return written


# ── Gọi API ingest ────────────────────────────────────────────────────────────

def post(base_url: str, table: str, rows: list[dict], api_key: str | None, timeout: int) -> dict:
    url = f"{base_url.rstrip('/')}/api/v1/ingest/{table}"
    body = json.dumps({"rows": rows, "source": "seed-kcb-50"}, ensure_ascii=False).encode()
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Content-Type", "application/json")
    if api_key:
        req.add_header("X-API-Key", api_key)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{table}: HTTP {e.code} — {e.read().decode('utf-8', 'replace')[:600]}") from e


def purge(days: list[date], schema: str, host: str, port: int, user: str) -> None:
    """Xoá fact của các ngày sắp seed. Không xoá dim — dim là master, seed sẽ upsert đè."""
    import trino
    cur = trino.dbapi.connect(host=host, port=port, user=user).cursor()
    for d in days:
        cur.execute(
            f"DELETE FROM {schema}.fact_kham_chua_benh "
            f"WHERE date(time_dang_ky_kham) = DATE '{d:%Y-%m-%d}'")
        print(f"  đã xoá fact ngày {d:%d/%m/%Y}: {cur.fetchall()[0][0]} dòng")


# ── Tóm tắt để đối chiếu với Dashboard ────────────────────────────────────────

def summary(ngay: date, rows: list[dict], now: datetime) -> str:
    kham = {i: desc for i, _, desc in TRANG_THAI_KHAM}
    xn = {i: desc for i, _, desc in TRANG_THAI_XN}
    cho = [r for r in rows if r["trang_thai_kham_id"] == KT_CHO]
    phut = [round((now - datetime.fromisoformat(r["time_dang_ky_kham"])).total_seconds() / 60)
            for r in cho]
    lines = [f"── {ngay:%d/%m/%Y} · {len(rows)} lượt khám"]
    for i, desc in kham.items():
        lines.append(f"     {desc:<14} {sum(r['trang_thai_kham_id'] == i for r in rows):>3}")
    for i, desc in xn.items():
        lines.append(f"     XN · {desc:<26} {sum(r['trang_thai_xn_id'] == i for r in rows):>3}")
    lines += [
        f"     Ca cấp cứu                 {sum(r['is_ca_cap_cuu'] for r in rows):>3}"
        f"  (chưa phân công: {sum(r['is_ca_cap_cuu'] and not r['is_phan_cong_KCB'] for r in rows)})",
        f"     Nhập viện                  {sum(bool(r['trang_thai_nhap_vien']) for r in rows):>3}",
    ]
    if phut and ngay == now.date():
        lines.append(f"     → card KPI lúc {now:%H:%M}: chờ TB {sum(phut) / len(phut):.0f}' · "
                     f"chờ tối đa {max(phut)}'")
    return "\n".join(lines)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--base-url", default="http://192.168.100.60:8000")
    p.add_argument("--days", default="today",
                   help="Danh sách ngày YYYY-MM-DD, phẩy ngăn cách. Mặc định: hôm nay.")
    p.add_argument("--seed", type=int, default=2026)
    p.add_argument("--schema", default="iceberg.hdos_silver", help="Schema đích trong file SQL")
    p.add_argument("--out-dir", default=None, help="Xuất CSV + SQL vào thư mục này")
    p.add_argument("--purge", action="store_true",
                   help="Xoá fact của các ngày đó trên Trino trước khi seed")
    p.add_argument("--trino-host", default="192.168.100.60")
    p.add_argument("--trino-port", type=int, default=8080)
    p.add_argument("--trino-user", default="hdos")
    p.add_argument("--api-key", default=None)
    p.add_argument("--timeout", type=int, default=120)
    p.add_argument("--dry-run", action="store_true", help="Không gọi API (vẫn xuất file)")
    args = p.parse_args()

    now = datetime.now().replace(microsecond=0)
    days = ([now.date()] if args.days == "today"
            else [date.fromisoformat(s.strip()) for s in args.days.split(",")])

    dims = dim_rows()
    facts = {d: build_day(d, now, args.seed) for d in days}

    print(f"[seed-kcb-50] {len(dims)} bảng dim · {len(days)} ngày × {TOTAL} lượt khám")
    for d, rows in facts.items():
        print(summary(d, rows, now))

    if args.out_dir:
        for f in write_outputs(Path(args.out_dir), args.schema, dims, facts):
            print(f"  ✓ {f}")

    if args.dry_run:
        print("(dry-run — chưa gọi API)")
        return 0

    if args.purge:
        purge(days, args.schema, args.trino_host, args.trino_port, args.trino_user)

    try:
        for table, rows in dims.items():       # DIM trước, FACT sau (fact tham chiếu dim)
            r = post(args.base_url, table, rows, args.api_key, args.timeout)
            print(f"  ✓ {table:<22} {r.get('rows', len(rows)):>3} dòng · silver={r.get('silver', {}).get('status')}")
        for d, rows in facts.items():
            r = post(args.base_url, "fact_kham_chua_benh", rows, args.api_key, args.timeout)
            print(f"  ✓ fact {d:%Y-%m-%d}        {r.get('rows', len(rows)):>3} dòng · silver={r.get('silver', {}).get('status')}")
    except RuntimeError as e:
        print(f"✗ {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
