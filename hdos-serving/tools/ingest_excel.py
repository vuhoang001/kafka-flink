#!/usr/bin/env python3
"""Ingest dữ liệu từ file Excel (mỗi SHEET = 1 bảng) vào API ingest.

Đọc từng sheet → dùng dòng đầu làm header → mỗi dòng còn lại thành 1 bản ghi →
POST /api/v1/ingest/<ten_sheet>. Tên sheet phải trùng tên bảng ingest hợp lệ
(dim_phong_ban, fact_kham_chua_benh, ...). Sheet lạ sẽ bị bỏ qua (báo).

Xử lý kiểu dữ liệu:
  * datetime/date  → chuỗi ISO-8601 (đúng thứ ingest/silver mong đợi).
  * "Yes"/"No"     → giữ nguyên (pydantic tự hiểu ra bool cho is_* ; silver _bool đổi).
  * số ở cột kiểu str (vd trang_thai_ylenh_thuoc) → tự ép sang chuỗi cho khớp schema.

Thứ tự gửi: DIM trước, FACT sau (khoá ngoại). Silver upsert theo PK nên chạy lại =
ghi đè, không nhân đôi.

CHẠY:
    python tools/ingest_excel.py --file data/seed_data_mart_kham_chua_benh.xlsx --dry-run
    python tools/ingest_excel.py --file data/seed_data_mart_kham_chua_benh.xlsx \
        --base-url http://192.168.100.60:8000
"""

import argparse
import json
import sys
import urllib.error
import urllib.request
from datetime import date, datetime

import openpyxl

# Cho phép import `app.*` khi chạy dạng `python tools/ingest_excel.py` (sys.path[0]
# là thư mục tools/, không phải gốc hdos-serving).
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent))

# Bảng ingest hợp lệ + model để validate/ép kiểu trước khi gửi.
try:
    from app.modules.ingest.schemas import INGEST_TABLES
except Exception:      # chạy ngoài context app vẫn được (bỏ validate)
    INGEST_TABLES = {}


def _cell(v):
    """Ô Excel → giá trị JSON-được: datetime/date → ISO; còn lại giữ nguyên."""
    if isinstance(v, datetime):
        return v.strftime("%Y-%m-%dT%H:%M:%S")
    if isinstance(v, date):
        return v.isoformat()
    return v


def read_sheets(path: str) -> list[tuple[str, list[dict]]]:
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    out = []
    for ws in wb.worksheets:
        it = ws.iter_rows(values_only=True)
        headers = [h for h in next(it)]
        rows = []
        for r in it:
            if r is None or all(c is None for c in r):
                continue
            row = {h: _cell(v) for h, v in zip(headers, r) if h is not None}
            rows.append(row)
        out.append((ws.title, rows))
    return out


def coerce_to_model(table: str, row: dict) -> dict:
    """Ép kiểu tối thiểu để qua pydantic: số ở cột kiểu str → chuỗi (retry theo lỗi)."""
    model = INGEST_TABLES.get(table)
    if model is None:
        return row
    from pydantic import ValidationError
    for _ in range(8):
        try:
            model.model_validate(row)
            return row
        except ValidationError as e:
            fixed = False
            for err in e.errors():
                if err["type"] == "string_type" and err["loc"]:
                    f = err["loc"][0]
                    if f in row and row[f] is not None and not isinstance(row[f], str):
                        row[f] = str(row[f])
                        fixed = True
            if not fixed:
                # để server báo lỗi chi tiết nếu vẫn sai
                return row
    return row


def post(base_url, table, rows, api_key, timeout):
    url = f"{base_url.rstrip('/')}/api/v1/ingest/{table}"
    body = json.dumps({"rows": rows, "source": "excel-seed"}, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Content-Type", "application/json")
    if api_key:
        req.add_header("X-API-Key", api_key)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:1500]}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"Không kết nối được {url}: {e.reason}") from e


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--file", required=True, help="Đường dẫn file .xlsx")
    p.add_argument("--base-url", default="http://192.168.100.60:8000")
    p.add_argument("--api-key", default=None)
    p.add_argument("--batch-size", type=int, default=5000)
    p.add_argument("--timeout", type=int, default=60)
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()

    sheets = read_sheets(args.file)
    # DIM trước, FACT sau (khoá ngoại).
    sheets.sort(key=lambda s: (1 if s[0].startswith("fact") else 0, s[0]))

    failed = False
    for table, rows in sheets:
        tag = "" if (not INGEST_TABLES or table in INGEST_TABLES) else "  (BẢNG LẠ — bỏ qua)"
        print(f"\n{table}: {len(rows)} dòng{tag}")
        if INGEST_TABLES and table not in INGEST_TABLES:
            continue
        rows = [coerce_to_model(table, r) for r in rows]
        if args.dry_run:
            for r in rows[:2]:
                print("   " + json.dumps(r, ensure_ascii=False))
            if len(rows) > 2:
                print(f"   ... còn {len(rows) - 2} dòng")
            continue
        for i in range(0, len(rows), args.batch_size):
            try:
                res = post(args.base_url, table, rows[i:i + args.batch_size], args.api_key, args.timeout)
                print(f"   ✓ {res.get('rows', 0)} dòng → raw: {res.get('path','?').split('/')[-1]} | silver: {res.get('silver',{}).get('status')}")
            except RuntimeError as e:
                print(f"   ✗ {e}", file=sys.stderr)
                failed = True
                break

    if args.dry_run:
        print("\n(dry-run — chưa gọi API)")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
