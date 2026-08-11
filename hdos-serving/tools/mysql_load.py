#!/usr/bin/env python3
"""DỰNG DATABASE MOCK: tạo schema MySQL + nạp toàn bộ bộ seed vào đó.

    python tools/mysql_load.py                 # tạo bảng (nếu chưa có) + nạp 63 bảng
    python tools/mysql_load.py --drop          # xoá bảng cũ rồi dựng lại từ đầu
    python tools/mysql_load.py --only dim_benh_nhan --only fact_thu_ngan
    python tools/mysql_load.py --check         # ĐỐI CHIẾU MySQL với CSV, không ghi gì
    python tools/mysql_load.py --emit-ddl      # ghi lại mysql/schema.sql từ TABLE_SPECS
    python tools/mysql_load.py --check-ddl     # mysql/schema.sql có còn khớp không

CÁI GÌ VÀO ĐÂU. Schema sinh từ `silver.TABLE_SPECS` (kiểu cột, khoá chính), dữ
liệu lấy từ `seed/*.csv` — CSV vẫn là nơi bộ mock được viết ra và commit, MySQL là
BẢN SAO CÓ SCHEMA của chính bộ đó, để `seed_reset.py --source mysql` có một hệ
nguồn thật sự mà đọc. Muốn đổi dữ liệu thì hoặc sửa CSV rồi nạp lại vào đây, hoặc
sửa thẳng trong MySQL (nó là database, không ai cấm) — chỉ cần nhớ `--check` sẽ
báo lệch, vì đó đúng là việc của nó.

KHÔNG TỊNH TIẾN THỜI GIAN Ở BƯỚC NÀY. MySQL giữ nguyên mốc neo 2026-07-27 y như
CSV; việc dịch mốc về "hôm nay" là của `seed_reset.py` lúc nạp lên API, và phải
nằm ở đó chứ không ở đây — dịch sẵn trong database thì mỗi lần dựng lại database
là dữ liệu mang một mốc khác, không còn tái lập được.

`--check` là thứ chứng minh "hai nguồn, một bộ dữ liệu" chứ không phải lời hứa:
nó đọc CẢ HAI nguồn qua đúng đường ống của `seed_reset` (`read_table`, không tịnh
tiến) rồi so từng ô của payload cuối cùng — thứ thật sự được POST đi.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import mysql_source as ms  # noqa: E402
from seed_reset import doc_o_csv, doc_o_mysql, read_table  # noqa: E402

DDL_PATH = Path(__file__).resolve().parents[1] / "mysql" / "schema.sql"


def tao_bang(conn, tables: list[str], drop: bool) -> None:
    cur = conn.cursor()
    if drop:
        # Bộ seed không khai FOREIGN KEY (xem README) nên không cần tắt kiểm khoá;
        # xoá theo thứ tự ngược (fact trước dim) vẫn giữ cho ý nghĩa đúng.
        for t in reversed(tables):
            cur.execute(f"DROP TABLE IF EXISTS `{t}`")
        print(f"[drop] {len(tables)} bảng")
    for t in tables:
        cur.execute(ms.ddl_bang(t).rstrip(";"))
    conn.commit()
    print(f"[schema] {len(tables)} bảng sẵn sàng")


def nap(conn, seed_dir: Path, tables: list[str]) -> int:
    tong = 0
    for t in tables:
        rows = doc_o_csv(seed_dir, t)
        n = ms.write_rows(conn, t, rows)
        conn.commit()
        print(f"  + {t:38s} {n:5d} dòng")
        tong += n
    print(f"\nĐã nạp {tong} dòng / {len(tables)} bảng vào MySQL.")
    return tong


def doi_chieu(conn, seed_dir: Path, tables: list[str]) -> int:
    """So payload cuối (đã ép kiểu canonical) giữa hai nguồn. Trả số bảng lệch."""
    from datetime import timedelta
    lech = 0
    for t in tables:
        a = read_table(doc_o_csv(seed_dir, t), t, 0, timedelta(0))
        b = read_table(doc_o_mysql(conn, t), t, 0, timedelta(0))
        khoa = ms.cot_khoa(t)
        ka = {tuple(str(r[c]) for c in khoa): r for r in a}
        kb = {tuple(str(r[c]) for c in khoa): r for r in b}
        thieu, thua = sorted(ka.keys() - kb.keys()), sorted(kb.keys() - ka.keys())
        o_lech = []
        for k in ka.keys() & kb.keys():
            for c in ka[k]:
                if ka[k][c] != kb[k][c]:
                    o_lech.append(f"{k} .{c}: csv={ka[k][c]!r} mysql={kb[k][c]!r}")
        if thieu or thua or o_lech:
            lech += 1
            print(f"  ✗ {t:38s} thiếu {len(thieu)} · thừa {len(thua)} · ô lệch {len(o_lech)}")
            for d in (thieu[:3] + thua[:3]):
                print(f"      khoá {d}")
            for d in o_lech[:5]:
                print(f"      {d}")
        else:
            print(f"  ✓ {t:38s} {len(a):5d} dòng khớp")
    print(f"\n{len(tables) - lech}/{len(tables)} bảng khớp." + (f"  ({lech} bảng LỆCH)" if lech else ""))
    return lech


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed-dir", default=str(Path(__file__).resolve().parents[1] / "seed"))
    ap.add_argument("--only", action="append", help="chỉ xử lý bảng này (lặp được)")
    ap.add_argument("--drop", action="store_true", help="DROP rồi tạo lại bảng")
    ap.add_argument("--check", action="store_true", help="chỉ đối chiếu MySQL với CSV")
    ap.add_argument("--emit-ddl", nargs="?", const=str(DDL_PATH), metavar="PATH",
                    help=f"ghi script DDL ra file (mặc định {DDL_PATH})")
    ap.add_argument("--check-ddl", action="store_true",
                    help="kiểm mysql/schema.sql còn khớp TABLE_SPECS không")
    args = ap.parse_args()

    tables = ms.TABLES
    if args.only:
        la = set(args.only)
        if la - set(ms.TABLES):
            raise SystemExit(f"Bảng không có trong bộ seed: {sorted(la - set(ms.TABLES))}")
        tables = [t for t in ms.TABLES if t in la]

    # Hai nhánh chỉ đụng file, không cần database — để chạy được cả trên máy chưa
    # cài driver / chưa bật container.
    if args.check_ddl:
        if not DDL_PATH.exists():
            print(f"✗ chưa có {DDL_PATH} — chạy `make mysql-ddl`")
            return 1
        if DDL_PATH.read_text(encoding="utf-8") != ms.schema_sql():
            print(f"✗ {DDL_PATH} LỆCH khỏi TABLE_SPECS — chạy `make mysql-ddl` rồi commit")
            return 1
        print(f"✓ {DDL_PATH} khớp TABLE_SPECS ({len(ms.TABLES)} bảng)")
        return 0
    if args.emit_ddl:
        out = Path(args.emit_ddl)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(ms.schema_sql(), encoding="utf-8")
        print(f"Đã ghi {out} — {len(ms.TABLES)} bảng")
        return 0

    cfg = ms.cau_hinh()
    print(f"MySQL nguồn: {cfg['user']}@{cfg['host']}:{cfg['port']}/{cfg['database']}\n")
    conn = ms.connect()
    try:
        if args.check:
            return 1 if doi_chieu(conn, Path(args.seed_dir), tables) else 0
        tao_bang(conn, tables, args.drop)
        nap(conn, Path(args.seed_dir), tables)
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
