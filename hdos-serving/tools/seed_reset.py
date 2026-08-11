#!/usr/bin/env python3
"""RESET dữ liệu mock: xoá sạch RAW + SILVER rồi nạp lại từ NGUỒN MOCK — MỘT lệnh.

    python tools/seed_reset.py                                    # xoá cả 2 tầng + nạp lại
    python tools/seed_reset.py --base-url http://192.168.100.60:8000
    python tools/seed_reset.py --dry-run                           # chỉ in kế hoạch
    python tools/seed_reset.py --only fact_kham_chua_benh          # một bảng
    python tools/seed_reset.py --skip-wipe                         # chỉ nạp (upsert)
    python tools/seed_reset.py --keep-raw                          # giữ nhật ký raw
    python tools/seed_reset.py --source mysql                      # đọc từ MySQL nguồn

HAI NGUỒN, MỘT ĐƯỜNG ỐNG. `--source csv` (mặc định) đọc `seed/*.csv`;
`--source mysql` đọc database MySQL đóng vai hệ nguồn (xem `tools/mysql_source.py`
và `mysql/README.md`). Khác nhau ĐÚNG ở bước lấy ô dữ liệu thô — `doc_o_csv` vs
`doc_o_mysql`, cả hai trả cùng một dạng {cột: chuỗi}. Từ đó trở đi (tịnh tiến
thời gian, tính lại dim_date, ép kiểu canonical, POST) là chung một nhánh code,
nên hai nguồn không có chỗ nào để trôi khỏi nhau. Kiểm chứng:
`tools/mysql_load.py --check`.

Làm gì, theo thứ tự:

  1. XOÁ SILVER — `DELETE FROM <silver>.<bảng>` cho 56 bảng, fact trước dim. Bảng
     chưa tồn tại thì bỏ qua (ingest sẽ tự tạo lúc nạp).
  1b. XOÁ RAW   — xoá NDJSON dưới `hdos-raw-seed/<bảng>/` của đúng 56 bảng đó.
     MẶC ĐỊNH LÀ XOÁ. Giữ lại raw thì "reset" chỉ đúng một nửa: mỗi lần chạy raw
     phình thêm một lô trong khi silver chỉ có bộ mới nhất, và người đi soi
     `hdos-raw/` không còn cách nào biết lô nào còn hiệu lực. Muốn giữ nhật ký
     append-only thì nói rõ bằng `--keep-raw`.
     (`--skip-wipe` chặn cả hai bước 1 và 1b.)
  2. TỊNH TIẾN THỜI GIAN — CSV neo ở `seed_build.ANCHOR_NOW` (2026-07-27 12:00);
     mặc định dịch sao cho mốc neo = LÚC CHẠY, tính theo GIỜ VN (xem
     `bay_gio_dia_phuong`). Timestamp dịch cả ngày lẫn giờ, cột ngày/khoá ngày
     chỉ dịch theo ngày. Không có bước này thì hôm sau mọi màn hình lọc
     `current_date` (KPI chờ khám, /emergency-unassigned, phòng mổ đang chạy…)
     trống trơn, và số phút chờ ra âm. Tắt bằng `--no-shift`.
  3. NẠP  — POST từng bảng lên `/api/v1/ingest/<bảng>`, dim trước fact. Đây là
     ĐÚNG đường dữ liệu thật vẫn đi (validate pydantic → raw NDJSON → upsert
     silver), nên seed không cần đặc quyền gì riêng và không thêm nhánh code nào
     vào app.

Ô TRỐNG TRONG CSV = NULL. Bắt buộc phải đổi "" thành null trước khi POST: cột
kiểu `str | None` mà nhận chuỗi rỗng thì silver ghi '' chứ không phải NULL, và
mọi điều kiện `IS NULL` (ca chưa phân công bác sĩ, ca đang mổ, giường đang nằm)
sẽ sai hết.

Chạy được cả từ host lẫn trong container. Không thêm dependency nào: POST bằng
`urllib` (stdlib), xoá bằng `trino` (đã có sẵn), và KHÔNG import silver.py nên
không cần pyarrow/pyiceberg. Bước xoá raw cần thêm boto3 (cũng đã có sẵn).
(Có import `app/modules/ingest/schemas.py` để ép kiểu — file đó chỉ cần pydantic,
không kéo theo pyarrow, nên ràng buộc trên vẫn giữ nguyên.)
"""

import argparse
import csv
import os
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pydantic import ValidationError  # noqa: E402

from app.modules.ingest.schemas import INGEST_TABLES  # noqa: E402
from seed_build import ANCHOR, ANCHOR_NOW, COLUMNS  # noqa: E402  (cùng thư mục tools/)

# Cột ngày dạng số YYYYMMDD — tịnh tiến phải parse rồi format lại, không cộng thẳng.
DATE_KEY_COLS = {"ngay_key", "date_key_chi_dinh", "date_key_tra_kq", "date_key"}
# Khoá THÁNG dạng YYYYMM (`fact_ke_hoach_doanh_thu.thang_key`). Không dịch được
# theo NGÀY: cộng số ngày vào một khoá tháng là vô nghĩa, mà để nguyên thì kế
# hoạch vẫn ghi tháng 7 trong khi doanh thu đã trôi sang tháng 8 — card
# "% kế hoạch" chia cho một mẫu số không tồn tại và hiện "—" mãi.
#
# Bước dịch tính bằng SỐ THÁNG giữa mốc neo và mốc neo đã dịch (xem `_buoc_thang`),
# không phải days // 30: dịch 5 ngày từ 27/07 sang 01/08 là SANG THÁNG, còn dịch 5
# ngày từ 10/07 thì không — phép chia xấp xỉ sai đúng ở những lần reset gần cuối tháng.
MONTH_KEY_COLS = {"thang_key"}
# Ngày sinh KHÔNG dịch — dịch thì tuổi bệnh nhân trôi theo mỗi lần reset.
#
# Mốc đầu/cuối KỲ ĐÁNH GIÁ (M10) cũng không dịch, vì lý do khác: chúng là mốc
# LỊCH của chính `ma_ky` ("2026-Q2" bắt đầu 01/04/2026), mà `ma_ky` là chuỗi nên
# không dịch được. Dịch một nửa thì quý 2 bắt đầu ngày 03/04 — kỳ đánh giá tự mâu
# thuẫn với mã của nó. Hệ quả đã biết và chấp nhận: sau nhiều lần reset, dữ liệu
# ca mổ/khám trôi sang tháng khác trong khi kỳ vẫn ghi 2026-Q3; vì thế mọi truy
# vấn M10 neo theo KỲ MỚI NHẤT CÓ DỮ LIỆU chứ không theo `current_date`.
NO_SHIFT_COLS = {"ngay_sinh", "ngay_bat_dau", "ngay_ket_thuc"}
# Mã nghiệp vụ có nhúng ngày YYYYMMDD; vá luôn cho mã khớp ngày sau khi dịch.
# `vat_tu_ca_mo_id` = "<ca_phau_thuat_id>-<nn>" nên phải vá cùng một nhịp với
# `ca_phau_thuat_id`, không thì khoá con trỏ về ngày cũ trong khi FK đã dịch.
ID_DATE_COLS = {"so_kham_benh_id", "ca_phau_thuat_id", "ma_mau", "ma_phieu_cd",
                "accession_number", "vat_tu_ca_mo_id",
                # M06: mã chỉ định / mã phiếu thu cũng nhúng YYYYMMDD. Không vá thì
                # `CD20260727-00012` nằm cạnh `date_key = 20260801` — mã nói một
                # ngày, cột ngày nói một ngày khác, và người đi tra lỗi tin vào mã.
                "id_chi_dinh", "id_thu_ngan"}
# Khoá ngày SUY RA TỪ timestamp cùng hàng. Vì timestamp dịch cả phần giờ nên nó
# có thể qua nửa đêm, trong khi cột ngày chỉ dịch theo ngày — lệch nhau là join
# sang dim_date ra sai ngày. Tính lại từ timestamp đã dịch thì luôn khớp.
DERIVED_DATE_KEYS = {
    "fact_ket_qua_xn": {"date_key_chi_dinh": "t_chi_dinh", "date_key_tra_kq": "t_tra_kq"},
    "fact_cdha": {"date_key_chi_dinh": "t_chi_dinh", "date_key_tra_kq": "t_tra_kq"},
    "fact_phau_thuat": {"ngay_key": "time_bat_dau_phau_thuat"},
}

_TS = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}$")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DKEY = re.compile(r"^\d{8}$")
_MKEY = re.compile(r"^\d{6}$")
_EMBEDDED = re.compile(r"(?<!\d)(\d{8})(?!\d)")

THU_VN = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật"]
NGAY_LE = {(1, 1), (4, 30), (5, 1), (9, 2)}

# Thứ tự nạp: dim trước fact (COLUMNS đã khai đúng thứ tự đó).
LOAD_ORDER = list(COLUMNS)


def _buoc_thang(days: int) -> int:
    """Số THÁNG mà mốc neo đi qua khi dịch `days` ngày. Xem `MONTH_KEY_COLS`."""
    moi = ANCHOR + timedelta(days=days)
    return (moi.year - ANCHOR.year) * 12 + (moi.month - ANCHOR.month)


def shift_value(col: str, val: str, days: int, delta: timedelta) -> object:
    """Một ô CSV → giá trị JSON, đã tịnh tiến nếu cần. "" → None.

    Hai bước nhảy KHÁC NHAU, cố ý:
      · timestamp dịch nguyên `delta` (ngày + giờ) — để "đang chờ 42 phút" vẫn là
        42 phút thật tại thời điểm reset, chứ không thành số âm hay vài trăm phút.
      · cột ngày / khoá ngày chỉ dịch theo SỐ NGÀY — chúng là hạt ngày, cộng thêm
        phần giờ vào là vô nghĩa.
    """
    if val == "":
        return None
    if col in NO_SHIFT_COLS or (days == 0 and not delta):
        return val
    if col in DATE_KEY_COLS and _DKEY.match(val):
        d = datetime.strptime(val, "%Y%m%d").date() + timedelta(days=days)
        return d.strftime("%Y%m%d")
    if col in MONTH_KEY_COLS and _MKEY.match(val):
        tong = int(val[:4]) * 12 + (int(val[4:]) - 1) + _buoc_thang(days)
        return f"{tong // 12:04d}{tong % 12 + 1:02d}"
    if _TS.match(val):
        return (datetime.fromisoformat(val) + delta).strftime("%Y-%m-%dT%H:%M:%S")
    if _DATE.match(val):
        return (date.fromisoformat(val) + timedelta(days=days)).isoformat()
    if days == 0:
        return val
    if col in ID_DATE_COLS:
        def _fix(m):
            try:
                d = datetime.strptime(m.group(1), "%Y%m%d").date() + timedelta(days=days)
            except ValueError:
                return m.group(1)
            return d.strftime("%Y%m%d")
        return _EMBEDDED.sub(_fix, val)
    return val


def bay_gio_dia_phuong() -> datetime:
    """"Bây giờ" theo GIỜ VN, không phải giờ của máy đang chạy.

    Cột time_* trong silver là timestamp KHÔNG kèm zone, mang giờ địa phương VN,
    và session Trino cũng đặt Asia/Ho_Chi_Minh (xem TRINO_TIMEZONE trong
    app/shared/trino_client.py — có nguyên đoạn chú thích về đúng cái bẫy này).
    Container chạy UTC, nên `datetime.now()` trong đó sớm hơn dữ liệu 7 tiếng:
    nạp xong thì mọi ca "đang chờ" hoá ra chờ hơn 400 phút. Vì thế phải quy về
    cùng một múi giờ với dữ liệu, bất kể tool chạy ở đâu.
    """
    tz_name = os.environ.get("TRINO_TIMEZONE", "Asia/Ho_Chi_Minh")
    try:
        from zoneinfo import ZoneInfo
        tz = ZoneInfo(tz_name)
    except Exception:
        # image slim có thể thiếu tzdata — lùi về offset cố định của giờ VN.
        tz = timezone(timedelta(hours=7))
    return datetime.now(tz).replace(tzinfo=None, second=0, microsecond=0)


def fix_dim_date(row: dict) -> dict:
    """dim_date có cột DẪN XUẤT từ ngày — dịch xong phải tính lại, không dịch được."""
    d = date.fromisoformat(row["ngay_day_du"])
    row["ngay_key"] = d.strftime("%Y%m%d")
    row["ngay"], row["thang"], row["nam"] = d.day, d.month, d.year
    row["quy"] = (d.month - 1) // 3 + 1
    row["thu_trong_tuan"] = THU_VN[d.weekday()]
    row["is_cuoi_tuan"] = "true" if d.weekday() >= 5 else "false"
    row["is_ngay_le"] = "true" if (d.month, d.day) in NGAY_LE else "false"
    return row


def doc_o_csv(seed_dir: Path, table: str) -> list[dict[str, str]]:
    """Một file seed → các ô THÔ (chuỗi, chưa tịnh tiến). "" giữ nguyên là "".

    Kiểm header ở đây chứ không ở nơi khác: lệch header nghĩa là CSV và
    `seed_build.COLUMNS` nói hai chuyện khác nhau, mà mọi bước sau đều tin vào
    COLUMNS. Phát hiện muộn thì lỗi hiện ra dưới dạng KeyError hoặc cột lệch chỗ.
    """
    path = seed_dir / f"{table}.csv"
    if not path.exists():
        raise SystemExit(f"Thiếu file seed: {path}")
    with path.open(encoding="utf-8") as f:
        reader = csv.DictReader(f)
        want = COLUMNS[table]
        if reader.fieldnames != want:
            raise SystemExit(
                f"{table}.csv lệch header.\n  cần : {want}\n  thấy: {reader.fieldnames}")
        return [{c: r[c] for c in want} for r in reader]


def doc_o_mysql(conn, table: str) -> list[dict[str, str]]:
    """Một bảng MySQL nguồn → các ô THÔ, cùng dạng hệt `doc_o_csv`."""
    from mysql_source import read_rows
    return read_rows(conn, table)


def read_table(cells: list[dict[str, str]], table: str, days: int,
               delta: timedelta = timedelta(0)) -> list[dict]:
    """Ô thô (từ nguồn bất kỳ) → payload sẵn sàng POST: tịnh tiến + ép kiểu."""
    want = COLUMNS[table]
    rows = [{c: shift_value(c, r[c], days, delta) for c in want} for r in cells]
    if table == "dim_date":
        rows = [fix_dim_date(r) for r in rows]
    for key_col, ts_col in DERIVED_DATE_KEYS.get(table, {}).items():
        for r in rows:
            if r.get(ts_col):
                r[key_col] = datetime.fromisoformat(r[ts_col]).strftime("%Y%m%d")
    return to_canonical(table, rows)


def to_canonical(table: str, rows: list[dict]) -> list[dict]:
    """Ép kiểu về đúng shape mà ingest API ghi xuống raw.

    VÌ SAO PHẢI CÓ, dù API cũng tự ép: `csv.DictReader` trả MỌI ô là `str`, và
    `fix_dim_date` ở trên còn gán thẳng chuỗi `"true"`/`"false"`. Trước 27/07/2026
    bộ seed vì thế bắn `"1"` / `"true"` trong khi `simulator.py` bắn `1` / `true`,
    hai công cụ cùng một repo ghi hai shape vào cùng một bảng raw — phía lake đọc
    JSON theo schema tường minh thì lệch kiểu một cột là mất NGUYÊN DÒNG, im lặng.

    Ép ở đây, không phải chỉ dựa vào API, vì hai lý do:
      * `--dry-run` không gọi API. Muốn thấy CSV hỏng kiểu trước khi nạp thật thì
        phải kiểm ngay lúc đọc file.
      * Ô CSV sai kiểu (vd `trang_thai_kham_id = "N/A"`) sẽ thành 422 cho CẢ LÔ ở
        phía API — thông báo chỉ tay vào chỉ số dòng trong lô, không phải dòng
        trong file. Dừng ở đây thì báo được đúng tên bảng + tên cột.

    Dùng CHÍNH model của ingest chứ không tự khai bảng kiểu: có bảng thứ hai là có
    chỗ để lệch, mà lệch kiểu chính là thứ vừa gây ra sự cố.
    """
    model = INGEST_TABLES.get(table)
    if model is None:            # bảng seed không đi qua ingest API — để nguyên
        return rows
    out = []
    for i, r in enumerate(rows):
        try:
            out.append(model.model_validate(r).model_dump(mode="json"))
        except ValidationError as e:
            hong = "; ".join(
                f"cột '{'.'.join(str(x) for x in er['loc'])}': {er['msg']}"
                for er in e.errors(include_url=False)[:5]
            )
            raise SystemExit(
                f"{table}.csv dòng {i + 2} không ép được kiểu — {hong}\n"
                f"  giá trị: {r}"
            ) from e
    return out


# ── Xoá silver qua Trino ──────────────────────────────────────────────────────
def wipe(tables: list[str], dry: bool) -> None:
    import trino

    schema_full = os.environ.get("HDOS_SILVER_SCHEMA", "hdos_silver.hdos_silver")
    catalog, schema = schema_full.split(".", 1)
    host = os.environ.get("TRINO_HOST", "192.168.100.60")
    port = int(os.environ.get("TRINO_PORT", "8080"))
    print(f"[xoá] {catalog}.{schema} qua Trino {host}:{port}")

    cur = trino.dbapi.connect(host=host, port=port,
                              user=os.environ.get("TRINO_USER", "hdos"),
                              catalog=catalog, schema=schema).cursor()
    cur.execute(
        "SELECT table_name FROM information_schema.tables WHERE table_schema = ?",
        (schema,))
    ton_tai = {r[0] for r in cur.fetchall()}

    # Fact trước dim — dim là danh mục, xoá sau cho gọn ý nghĩa.
    for t in reversed(tables):
        if t not in ton_tai:
            print(f"  - {t:38s} chưa có bảng, bỏ qua")
            continue
        cur.execute(f"SELECT count(*) FROM {catalog}.{schema}.{t}")
        truoc = cur.fetchall()[0][0]
        if dry:
            print(f"  - {t:38s} {truoc:6d} dòng (dry-run)")
            continue
        cur.execute(f"DELETE FROM {catalog}.{schema}.{t}")
        cur.fetchall()
        print(f"  - {t:38s} {truoc:6d} → 0")


def purge_raw(tables: list[str], dry: bool) -> None:
    """Xoá NDJSON mock trong raw zone — CHỈ prefix seed, không bao giờ chạm dữ liệu thật.

    Prefix ở đây PHẢI là `hdos-raw-seed/` (xem `app/modules/ingest/storage.py`):
    `hdos-raw/` là nơi bên thứ ba bắn dữ liệu THẬT sang, và raw chính là đường cứu
    hộ khi silver hỏng. Trỏ nhầm về `hdos-raw/` thì mỗi lần `make seed-reset` sẽ
    cuốn theo toàn bộ lô thật của partner — đúng thứ mà việc tách hai prefix sinh
    ra để chặn.
    """
    import boto3
    from botocore.config import Config

    bucket = os.environ.get("MINIO_BUCKET_HDOS", "hdos-warehouse")
    prefix = os.environ.get("HDOS_RAW_SEED_PREFIX", "hdos-raw-seed")
    s3 = boto3.client(
        "s3", endpoint_url=os.environ.get("MINIO_ENDPOINT", "http://192.168.100.66:9001"),
        aws_access_key_id=os.environ.get("AWS_ACCESS_KEY_ID", ""),
        aws_secret_access_key=os.environ.get("AWS_SECRET_ACCESS_KEY", ""),
        region_name=os.environ.get("AWS_REGION", "us-east-1"),
        config=Config(s3={"addressing_style": "path"}))
    print(f"[xoá raw] s3://{bucket}/{prefix}/")
    for t in tables:
        keys, token = [], None
        while True:
            kw = {"Bucket": bucket, "Prefix": f"{prefix}/{t}/"}
            if token:
                kw["ContinuationToken"] = token
            resp = s3.list_objects_v2(**kw)
            keys += [o["Key"] for o in resp.get("Contents", [])]
            if not resp.get("IsTruncated"):
                break
            token = resp["NextContinuationToken"]
        if not keys:
            continue
        if dry:
            print(f"  - {t:38s} {len(keys):5d} object (dry-run)")
            continue
        for i in range(0, len(keys), 1000):
            s3.delete_objects(Bucket=bucket,
                              Delete={"Objects": [{"Key": k} for k in keys[i:i + 1000]]})
        print(f"  - {t:38s} {len(keys):5d} object đã xoá")


# ── Nạp qua ingest API ────────────────────────────────────────────────────────
def post_rows(base_url: str, table: str, rows: list[dict], api_key: str | None) -> dict:
    """POST một lô lên ingest API. Dùng urllib để KHÔNG thêm dependency nào —
    image hdos-serving không cài `requests`."""
    import json
    import urllib.error
    import urllib.request

    body = json.dumps({"rows": rows, "source": "seed_reset"}, ensure_ascii=False).encode()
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
    except Exception as e:                       # API chưa lên / sai host
        return {"code": 0, "body": str(e)[:400]}


def kiem_quyen_ghi(base_url: str, api_key: str | None) -> None:
    """Thử quyền ghi TRƯỚC KHI XOÁ. Sai key thì thoát, không đụng vào dữ liệu.

    VÌ SAO CÓ HÀM NÀY — đã sập một lần trên .60 ngày 29/07/2026: thứ tự cũ là
    xoá (Trino + MinIO, không cần key) rồi mới nạp (cần key). Chạy nhầm với key
    sai thì bước xoá THÀNH CÔNG, bước nạp 401 toàn bộ, và demo trắng bảng — hỏng
    do đúng cái lệnh lẽ ra phải dựng nó lại. Sai key là chuyện biết trước được,
    nên phải biết trước khi xoá.

    Cách thử KHÔNG ĐỂ LẠI DẤU VẾT: POST vào một tên bảng không tồn tại. Router
    gọi `check_api_key` TRƯỚC `resolve_table` (xem ingest/router.py), nên
      · key sai  → 401
      · key đúng → 404
    và không nhánh nào ghi gì cả. Đừng đổi thành POST `rows: []` — cái đó ăn 400
    "Body rỗng", lẫn với lỗi thật.
    """
    r = post_rows(base_url, "__preflight_khong_ton_tai__", [{"x": 1}], api_key)
    if r["code"] == 401:
        raise SystemExit(
            "\n✗ DỪNG TRƯỚC KHI XOÁ: ingest API từ chối key.\n"
            f"  {base_url} trả 401 — {str(r['body'])[:200]}\n"
            "  Truyền đúng --api-key / INGEST_API_KEY rồi chạy lại. Dữ liệu còn nguyên.")
    if r["code"] == 0:
        raise SystemExit(
            f"\n✗ DỪNG TRƯỚC KHI XOÁ: không gọi được {base_url} — {str(r['body'])[:200]}\n"
            "  Dữ liệu còn nguyên.")
    # 404 = qua cửa auth, đúng như mong đợi. Mã khác (403/500…) cũng cho đi tiếp
    # nhưng nói ra, vì nó không phải thứ hàm này biết cách phán.
    if r["code"] != 404:
        print(f"[tiền kiểm] mã lạ {r['code']} (chờ 404) — vẫn chạy tiếp: {str(r['body'])[:120]}")
    else:
        print("[tiền kiểm] key ghi hợp lệ.\n")


def load(base_url: str, api_key: str | None, doc_o, tables: list[str],
         days: int, delta: timedelta, chunk: int, dry: bool) -> int:
    """`doc_o(table)` là NGUỒN — `doc_o_csv` hoặc `doc_o_mysql` đã gắn sẵn tham số."""
    tong, loi = 0, 0
    for t in tables:
        rows = read_table(doc_o(t), t, days, delta)
        if dry:
            print(f"  + {t:38s} {len(rows):5d} dòng (dry-run)")
            tong += len(rows)
            continue
        ok = 0
        for i in range(0, len(rows), chunk):
            lo = rows[i:i + chunk]
            r = post_rows(base_url, t, lo, api_key)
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
    print(f"\nĐã nạp {tong} dòng / {len(tables)} bảng." + (f"  ({loi} bảng có lỗi)" if loi else ""))
    return loi


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base-url", default=os.environ.get("SEED_BASE_URL", "http://localhost:8000"))
    ap.add_argument("--api-key", default=os.environ.get("INGEST_API_KEY"))
    ap.add_argument("--seed-dir", default=str(Path(__file__).resolve().parents[1] / "seed"))
    # NGUỒN dữ liệu mock. `mysql` đọc database hệ nguồn thay vì CSV — cùng bộ dữ
    # liệu, khác nơi cất giữ. Tham số kết nối lấy từ env MYSQL_SOURCE_* (xem
    # tools/mysql_source.py); `--seed-dir` khi đó không dùng tới.
    ap.add_argument("--source", choices=("csv", "mysql"), default=os.environ.get("SEED_SOURCE", "csv"),
                    help="nguồn dữ liệu mock: csv (mặc định) | mysql")
    ap.add_argument("--only", action="append", help="chỉ xử lý bảng này (lặp được)")
    ap.add_argument("--chunk", type=int, default=2000, help="số dòng mỗi lần POST")
    ap.add_argument("--no-shift", action="store_true",
                    help="giữ nguyên ngày trong CSV, không dịch về hôm nay")
    ap.add_argument("--skip-wipe", action="store_true", help="không xoá, chỉ nạp đè")
    # RESET = XOÁ CẢ HAI TẦNG, mặc định. Trước đây raw được giữ lại (phải thêm
    # --purge-raw mới xoá) với lý do nó là nhật ký append-only. Nhưng để lại raw
    # thì "reset" chỉ đúng một nửa: lần chạy sau raw phình thêm một lô nữa trong
    # khi silver chỉ có bộ mới nhất, và người đi soi `hdos-raw/` sẽ thấy dữ liệu
    # của những lần seed đã bị xoá khỏi silver từ lâu — không có cách nào biết lô
    # nào còn hiệu lực. Muốn giữ nhật ký thì nói rõ bằng --keep-raw.
    ap.add_argument("--keep-raw", action="store_true",
                    help="GIỮ NDJSON trong raw zone (mặc định là xoá cùng silver)")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    tables = LOAD_ORDER
    if args.only:
        la = set(args.only)
        if la - set(LOAD_ORDER):
            raise SystemExit(f"Bảng không có trong bộ seed: {sorted(la - set(LOAD_ORDER))}")
        tables = [t for t in LOAD_ORDER if t in la]

    bay_gio = bay_gio_dia_phuong()
    if args.no_shift:
        days, delta = 0, timedelta(0)
    else:
        delta = bay_gio - ANCHOR_NOW          # ngày + giờ, cho các cột timestamp
        days = (bay_gio.date() - ANCHOR).days  # chỉ ngày, cho cột ngày/khoá ngày
    # Mở nguồn TRƯỚC KHI XOÁ, cùng lý do với `kiem_quyen_ghi`: MySQL chưa lên hay
    # thiếu bảng là chuyện biết trước được, mà biết sau khi xoá thì demo trắng bảng.
    if args.source == "mysql":
        from mysql_source import cau_hinh, connect
        conn = connect()
        cfg = cau_hinh()
        doc_o = lambda t: doc_o_mysql(conn, t)  # noqa: E731
        print(f"Nguồn: MySQL {cfg['host']}:{cfg['port']}/{cfg['database']}")
    else:
        seed_dir = Path(args.seed_dir)
        doc_o = lambda t: doc_o_csv(seed_dir, t)  # noqa: E731
        print(f"Nguồn: CSV {args.seed_dir}")
    if args.no_shift:
        print("Tịnh tiến: KHÔNG (--no-shift) — giữ nguyên ngày giờ trong CSV")
    else:
        print(f"Mốc neo {ANCHOR_NOW:%Y-%m-%d %H:%M} → bây giờ {bay_gio:%Y-%m-%d %H:%M}: "
              f"timestamp dịch {delta.days:+d} ngày {delta.seconds // 3600:+d}h"
              f"{delta.seconds % 3600 // 60:02d}', cột ngày dịch {days:+d} ngày")
    print(f"Ingest API: {args.base_url}\n")

    # `--skip-wipe` nghĩa là "chỉ nạp đè, đừng xoá gì" nên nó chặn CẢ raw lẫn
    # silver — không thì cờ đó lại xoá mất raw đúng lúc người dùng bảo đừng xoá.
    if not args.skip_wipe:
        if not args.dry_run:
            kiem_quyen_ghi(args.base_url, args.api_key)
        wipe(tables, args.dry_run)
        print()
        if not args.keep_raw:
            purge_raw(tables, args.dry_run)
            print()
    return 1 if load(args.base_url, args.api_key, doc_o, tables,
                     days, delta, args.chunk, args.dry_run) else 0


if __name__ == "__main__":
    raise SystemExit(main())
