#!/usr/bin/env python3
"""Xoá SẠCH dữ liệu 7 bảng KHÁM CHỮA BỆNH trên iceberg.hdos_silver (để seed lại).

CHỈ đụng đúng 7 bảng exam; KHÔNG đụng nhóm nội trú/giường hay bảng nào khác.
Dùng trước khi ingest lại từ Excel để silver chỉ còn dữ liệu nguồn mới.

    python tools/reset_exam_silver.py                 # xoá thật
    python tools/reset_exam_silver.py --dry-run       # chỉ đếm, không xoá

Chỉ dùng gói `trino`.
"""

import argparse
import os
import sys

EXAM_TABLES = [
    "fact_kham_chua_benh",
    "dim_phong_ban",
    "dim_benh_nhan",
    "dim_nhan_vien",
    "dim_trang_thai_xn",
    "dim_tt_thanh_toan",
    "dim_trang_thai_kham",
]


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--host", default=os.environ.get("TRINO_HOST", "192.168.100.60"))
    p.add_argument("--port", type=int, default=int(os.environ.get("TRINO_PORT", "8080")))
    p.add_argument("--user", default=os.environ.get("TRINO_USER", "hdos"))
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()

    import trino
    cur = trino.dbapi.connect(host=args.host, port=args.port, user=args.user,
                              catalog="iceberg", schema="hdos_silver").cursor()

    def count(t):
        cur.execute(f"SELECT count(*) FROM iceberg.hdos_silver.{t}")
        return cur.fetchall()[0][0]

    for t in EXAM_TABLES:
        before = count(t)
        if args.dry_run:
            print(f"  {t}: {before} dòng (dry-run, không xoá)")
            continue
        cur.execute(f"DELETE FROM iceberg.hdos_silver.{t}")
        cur.fetchall()
        after = count(t)
        print(f"  {t}: {before} -> {after}")
    print("(dry-run)" if args.dry_run else "Đã xoá sạch 7 bảng exam.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
