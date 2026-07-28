#!/usr/bin/env python3
"""Sinh BỘ FILE MẪU (chỉ có dòng header) để nhập dữ liệu test bằng tay.

    python tools/seed_template.py                 # ghi seed-template/*.csv
    python tools/seed_template.py --out /tmp/x    # ra chỗ khác
    python tools/seed_template.py --check         # đối chiếu header file mẫu với COLUMNS

Vì sao có file này thay vì chép tay header từ `seed/*.csv`: `seed_reset.py` KHÔNG
tha thứ header lệch — nó so `reader.fieldnames` với `seed_build.COLUMNS` và dừng
ngay nếu khác một chữ hoặc khác thứ tự. Chép tay thì lệch lúc nào không biết; sinh
từ chính `COLUMNS` thì file mẫu và loader không thể rời nhau. Đổi cột trong
`COLUMNS` (sau khi đã sửa `silver.TABLE_SPECS`) thì chạy lại lệnh này, và
`--check` là thứ cho biết bộ mẫu đang commit đã cũ hay chưa.

KHÔNG ghi BOM: `seed_reset.py` mở file bằng `encoding="utf-8"`, có BOM thì tên cột
đầu tiên thành "﻿ma_..." và loader báo lệch header. Excel bản cũ lưu CSV kèm
BOM — xem README của thư mục mẫu để biết cách lưu đúng.
"""

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from seed_build import COLUMNS  # noqa: E402  (cùng thư mục tools/)

MAC_DINH = Path(__file__).resolve().parents[1] / "seed-template"


def viet(out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    for table, cols in COLUMNS.items():
        with (out / f"{table}.csv").open("w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(cols)
        print(f"  {table:38s} {len(cols):2d} cột")
    print(f"\nĐã ghi {len(COLUMNS)} file mẫu vào {out}.")
    return 0


def kiem(out: Path) -> int:
    """So header của bộ mẫu với COLUMNS — đúng phép so mà seed_reset.py sẽ làm."""
    lech = []
    for table, cols in COLUMNS.items():
        path = out / f"{table}.csv"
        if not path.exists():
            lech.append(f"{table}: thiếu file {path.name}")
            continue
        with path.open(encoding="utf-8") as f:
            got = next(csv.reader(f), None)
        if got != cols:
            lech.append(f"{table}: lệch header\n    cần : {cols}\n    thấy: {got}")
    for path in sorted(out.glob("*.csv")):
        if path.stem not in COLUMNS:
            lech.append(f"{path.name}: không phải bảng của luồng ingest")
    for l in lech:
        print("  ✗", l)
    print(f"OK — {len(COLUMNS)} file mẫu khớp COLUMNS." if not lech
          else f"{len(lech)} chỗ lệch. Chạy `python tools/seed_template.py` để sinh lại.")
    return 1 if lech else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(MAC_DINH), help=f"thư mục ghi (mặc định {MAC_DINH})")
    ap.add_argument("--check", action="store_true",
                    help="chỉ đối chiếu header, không ghi gì")
    args = ap.parse_args()
    out = Path(args.out)
    return kiem(out) if args.check else viet(out)


if __name__ == "__main__":
    raise SystemExit(main())
