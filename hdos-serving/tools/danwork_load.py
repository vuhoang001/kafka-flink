#!/usr/bin/env python3
"""NẠP dữ liệu do `dan_work/seed_connected_50.py` sinh ra, qua ingest API.

    cd dan_work && python3 seed_connected_50.py --out seed_out_connected
    cd dan_work && python3 check_connected_50.py seed_out_connected     # 27 bất biến
    python tools/danwork_load.py --in dan_work/seed_out_connected \
        --base-url http://192.168.100.60:8000

    python tools/danwork_load.py --in ... --dry-run       # đếm dòng, không POST
    python tools/danwork_load.py --in ... --only dim_benh_nhan

XOÁ TRƯỚC KHI NẠP LÀ VIỆC RIÊNG: `python tools/data_wipe.py`. Cố ý tách — nạp đè
lên dữ liệu cũ là upsert theo khoá tự nhiên, nên bộ cũ có bảng nào bộ mới không
sinh thì bảng đó VẪN CÒN dữ liệu cũ, lẫn vào bộ mới mà không có dấu hiệu gì.

Định dạng đầu vào (do bộ sinh quyết định):

    <in>/<bảng>/ingest_date=YYYY-MM-DD/<bảng>_<ts>_<batch>.json

JSONL — mỗi dòng một bản ghi. Ba trường `_ingested_at` / `_batch_id` / `_source`
của bộ sinh bị LOẠI trước khi POST: ingest API tự gắn lại bộ của nó, giữ lại thì
raw có hai bộ metadata chồng nhau và không biết cái nào là thật.

THỨ TỰ NẠP lấy từ `INGEST_TABLES` (dim trước fact) chứ không phải thứ tự
`os.listdir` — nạp fact trước dim thì silver vẫn ghi được nhưng mọi màn hình
JOIN vào dim sẽ trống cho tới lần nạp sau.

`source` PHẢI nằm trong `storage.SEED_SOURCES`, nếu không lô sẽ rơi vào prefix
`hdos-raw/` (vùng dữ liệu THẬT) và `data_wipe.py` không bao giờ dọn được.
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.modules.ingest.schemas import INGEST_TABLES  # noqa: E402
from app.modules.ingest.storage import SEED_SOURCES  # noqa: E402

# Khớp `SOURCE` trong dan_work/seed_connected_50.py.
SOURCE = "seed_connected_50"

# Metadata của bộ sinh — ingest API tự gắn lại, nên loại ở đây.
META_COLS = ("_ingested_at", "_batch_id", "_source")

LOAD_ORDER = list(INGEST_TABLES)


def read_table(in_dir: Path, table: str) -> list[dict]:
    """Đọc mọi file JSONL của một bảng. Không có thư mục ⇒ [] (bộ sinh không sinh
    bảng đó), khác hẳn với có thư mục mà rỗng."""
    tdir = in_dir / table
    if not tdir.is_dir():
        return []
    rows = []
    for f in sorted(tdir.rglob("*.json")):
        with f.open(encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                row = json.loads(line)
                rows.append({k: v for k, v in row.items() if k not in META_COLS})
    return rows


def post_rows(base_url: str, table: str, rows: list[dict], api_key: str | None) -> dict:
    """POST một lô. urllib (stdlib) để không thêm dependency — image hdos-serving
    không cài `requests`."""
    body = json.dumps({"rows": rows, "source": SOURCE}, ensure_ascii=False).encode()
    req = urllib.request.Request(f"{base_url}/api/v1/ingest/{table}", data=body,
                                 method="POST")
    req.add_header("Content-Type", "application/json")
    if api_key:
        req.add_header("X-API-Key", api_key)
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            return {"code": resp.status, "body": json.loads(resp.read().decode())}
    except urllib.error.HTTPError as e:
        return {"code": e.code, "body": e.read().decode()[:400]}
    except Exception as e:
        return {"code": 0, "body": str(e)[:400]}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--in", dest="in_dir", required=True,
                    help="thư mục output của seed_connected_50.py")
    ap.add_argument("--base-url", default=os.environ.get("SEED_BASE_URL", "http://localhost:8000"))
    ap.add_argument("--api-key", default=os.environ.get("INGEST_API_KEY"))
    ap.add_argument("--only", action="append", help="chỉ nạp bảng này (lặp được)")
    ap.add_argument("--chunk", type=int, default=2000, help="số dòng mỗi lần POST")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if SOURCE not in SEED_SOURCES:
        # Chặn tại chỗ thay vì để lô rơi vào vùng dữ liệu thật rồi mới phát hiện.
        raise SystemExit(
            f"TỪ CHỐI CHẠY: source {SOURCE!r} không có trong storage.SEED_SOURCES "
            f"({sorted(SEED_SOURCES)}). Lô sẽ ghi vào prefix dữ liệu THẬT và "
            "data_wipe.py sẽ không dọn được. Thêm tên vào SEED_SOURCES trước.")

    in_dir = Path(args.in_dir)
    if not in_dir.is_dir():
        raise SystemExit(f"Không thấy thư mục dữ liệu: {in_dir}")

    tables = LOAD_ORDER
    if args.only:
        la = set(args.only)
        if la - set(LOAD_ORDER):
            raise SystemExit(f"Bảng không có trong hợp đồng ingest: {sorted(la - set(LOAD_ORDER))}")
        tables = [t for t in LOAD_ORDER if t in la]

    # Bảng bộ sinh KHÔNG sinh: nói ra ngay từ đầu. Sau khi data_wipe chạy thì
    # chúng rỗng, và một dim rỗng làm mọi LEFT JOIN vào nó trả về NULL — màn hình
    # vẫn có dòng nhưng cột tên trống, rất dễ tưởng là lỗi truy vấn.
    co_du_lieu = {t for t in tables if (in_dir / t).is_dir()}
    thieu = [t for t in tables if t not in co_du_lieu]
    print(f"Nguồn: {in_dir}")
    print(f"Ingest API: {args.base_url}   source={SOURCE}")
    if thieu:
        print(f"\n⚠ {len(thieu)} bảng bộ sinh KHÔNG sinh, sẽ giữ nguyên trạng thái "
              f"hiện tại (rỗng nếu vừa wipe):")
        for t in thieu:
            print(f"    {t}")
    print()

    tong, loi = 0, 0
    for t in tables:
        rows = read_table(in_dir, t)
        if not rows:
            continue
        if args.dry_run:
            print(f"  + {t:38s} {len(rows):5d} dòng (dry-run)")
            tong += len(rows)
            continue
        ok = 0
        for i in range(0, len(rows), args.chunk):
            lo = rows[i:i + args.chunk]
            r = post_rows(args.base_url, t, lo, args.api_key)
            if r["code"] != 201:
                print(f"  ✗ {t}: HTTP {r['code']} — {str(r['body'])[:400]}")
                loi += 1
                break
            silver = r["body"].get("silver", {})
            if silver.get("status") not in (None, "ok", "disabled"):
                print(f"  ! {t}: raw OK nhưng silver lỗi — {str(silver)[:300]}")
                loi += 1
            ok += len(lo)
        print(f"  + {t:38s} {ok:5d} dòng")
        tong += ok

    print(f"\nĐã nạp {tong} dòng / {len(co_du_lieu)} bảng."
          + (f"  ({loi} bảng có lỗi)" if loi else ""))
    return 1 if loi else 0


if __name__ == "__main__":
    raise SystemExit(main())
