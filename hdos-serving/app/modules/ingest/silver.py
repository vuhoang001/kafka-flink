"""Đẩy 1 lô ingest thẳng từ raw → iceberg.hdos_silver.<table> (Parquet, PyIceberg).

Gọi NGAY trong request ingest, sau khi raw đã ghi xong. Vì thế API chạy phát là
dữ liệu vừa nằm ở `hdos-raw` (NDJSON append-only, để audit/replay) VỪA lên
`iceberg.hdos_silver.<table>` — bảng Iceberg có KIỂU (Parquet), query được luôn từ
Trino: `SELECT * FROM iceberg.hdos_silver.fact_kham_chua_benh`.

Vì sao PyIceberg chứ không Spark:
  * Xử lý phải xảy ra TRONG request (đồng bộ) — không thể bật Spark job mỗi POST.
  * Image Spark ở đây chỉ có S3FileIO của Iceberg, KHÔNG có hadoop-aws nên Spark
    cũng không `read.json("s3a://...")` được. PyIceberg đọc/ghi MinIO qua pyarrow.

Ghi vào BUCKET RIÊNG `hdos-warehouse` (không phải warehouse gốc): catalog bỏ qua
location của namespace nên phải ép LOCATION cho TỪNG bảng — giống hệt cách
`processing/spark/jobs/hdos/hdos_common.table_location()` làm cho luồng JDBC.

KHỬ TRÙNG (điểm sống còn): raw là append-only, bắn lại một lô = nhân đôi dòng. Nên
KHÔNG append mù. Mỗi lô: dedup trong lô theo khoá tự nhiên (bản cuối thắng), rồi
`overwrite(df, In(khoa, [các khoá trong lô]))` — xoá đúng các khoá đó rồi ghi bản
mới, trong MỘT commit. Bắn lại cùng khoá ⇒ cập nhật, không nhân đôi.
"""

import os
from datetime import date, datetime

import pyarrow as pa

BUCKET = os.environ.get("MINIO_BUCKET_HDOS", "hdos-warehouse")
NAMESPACE = "hdos_silver"

_catalog = None


def _catalog_singleton():
    """RestCatalog trỏ iceberg-rest + MinIO (khởi tạo lazy, dùng lại)."""
    global _catalog
    if _catalog is None:
        from pyiceberg.catalog.rest import RestCatalog

        _catalog = RestCatalog(
            "iceberg",
            **{
                "uri": os.environ.get("ICEBERG_REST_URI", "http://iceberg-rest:8181"),
                "warehouse": f"s3://{os.environ.get('MINIO_BUCKET', 'warehouse')}/",
                "s3.endpoint": os.environ.get("MINIO_ENDPOINT", "http://minio:9000"),
                "s3.access-key-id": os.environ.get("AWS_ACCESS_KEY_ID", "minio"),
                "s3.secret-access-key": os.environ.get("AWS_SECRET_ACCESS_KEY", "minio123"),
                "s3.path-style-access": "true",
                "s3.region": os.environ.get("AWS_REGION", "us-east-1"),
            },
        )
    return _catalog


# ── Converter: raw (str|int|None do JSON) → kiểu Silver ────────────────────────


def _str(v):
    return None if v is None else str(v)


def _int(v):
    if v is None or v == "":
        return None
    try:
        return int(v)
    except (ValueError, TypeError):
        return None


def _bool(v):
    if v is None:
        return None
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return bool(v)
    return str(v).strip().lower() in ("true", "1", "t", "yes")


def _date(v):
    if not v:
        return None
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


def _ts(v):
    # time_* là ISO-8601 'YYYY-MM-DDTHH:MM:SS'. Hỏng thì để NULL, đừng để một dòng
    # rác kéo chết cả lô — raw vẫn giữ giá trị gốc để truy lại.
    if not v:
        return None
    try:
        return datetime.fromisoformat(str(v))
    except ValueError:
        return None


def _float(v):
    # DECIMAL/NUMERIC (so_ngay_dt, so_gio_su_dung) — lưu float64 cho gọn.
    if v is None or v == "":
        return None
    try:
        return float(v)
    except (ValueError, TypeError):
        return None


# ── Đặc tả từng bảng: khoá tự nhiên + (cột, kiểu Iceberg, converter) ───────────
#
# Chỉ lấy đúng cột cần — raw để extra="allow" nên có thể kèm cột thừa, Silver bỏ
# qua. Cột khai ở đây mà một lô cũ chưa gửi ⇒ r.get(name) = None ⇒ NULL, không lỗi.

_META = [
    ("_ingested_at", pa.string(), _str),   # truy vết: lô nào, lúc nào, ai bắn
    ("_batch_id", pa.string(), _str),
    ("_source", pa.string(), _str),
]

TABLE_SPECS = {
    "dim_phong_ban": {
        "key": "ma_phong_ban",
        "cols": [
            ("ma_phong_ban", pa.string(), _str),
            ("ten_phong_ban", pa.string(), _str),
            ("loai_phong_ban", pa.string(), _str),
            ("so_giuong", pa.int32(), _int),
        ],
    },
    "dim_benh_nhan": {
        "key": "ma_benh_nhan",
        "cols": [
            ("ma_benh_nhan", pa.string(), _str),
            ("ten_benh_nhan", pa.string(), _str),
            ("gioi_tinh", pa.string(), _str),
            ("ngay_sinh", pa.date32(), _date),
            ("dia_chi", pa.string(), _str),
            ("so_dien_thoai", pa.string(), _str),
            ("so_bhyt", pa.string(), _str),
        ],
    },
    "dim_nhan_vien": {
        "key": "ma_nhan_vien",
        "cols": [
            ("ma_nhan_vien", pa.string(), _str),
            ("ten_nhan_vien", pa.string(), _str),
            ("vai_tro", pa.string(), _str),
            ("khoa", pa.string(), _str),
            ("gioi_tinh", pa.string(), _str),
        ],
    },
    "dim_trang_thai_xn": {
        "key": "trang_thai_xn_id",
        "cols": [
            ("trang_thai_xn_id", pa.int32(), _int),
            ("trang_thai_xn_desc", pa.string(), _str),
        ],
    },
    "dim_tt_thanh_toan": {
        "key": "ma_tt_thanh_toan",
        "cols": [
            ("ma_tt_thanh_toan", pa.int32(), _int),
            ("ma_thanh_toan_decs", pa.string(), _str),
        ],
    },
    "dim_trang_thai_kham": {
        "key": "trang_thai_kham_id",
        "cols": [
            ("trang_thai_kham_id", pa.int32(), _int),
            ("trang_thai_kham_desc", pa.string(), _str),
        ],
    },
    "fact_kham_chua_benh": {
        "key": "so_kham_benh_id",
        "cols": [
            ("so_kham_benh_id", pa.string(), _str),
            ("benh_nhan_ma", pa.string(), _str),
            ("benh_nhan_ten", pa.string(), _str),
            ("ma_nhan_vien", pa.string(), _str),
            ("ma_phong_ban", pa.string(), _str),
            ("trang_thai_kham_id", pa.int32(), _int),
            ("trang_thai_xn_id", pa.int32(), _int),
            ("ma_tt_thanh_toan", pa.int32(), _int),
            ("trang_thai_ylenh_thuoc", pa.string(), _str),
            ("is_ca_cap_cuu", pa.bool_(), _bool),
            ("is_phan_cong_KCB", pa.bool_(), _bool),
            ("trang_thai_nhap_vien", pa.bool_(), _bool),   # có dẫn tới nhập viện?
            ("time_dang_ky_kham", pa.timestamp("us"), _ts),
            ("time_bat_dau_kham", pa.timestamp("us"), _ts),
            ("time_chi_dinh_cls", pa.timestamp("us"), _ts),
            ("time_lay_mau", pa.timestamp("us"), _ts),
            ("time_chay_may_xn", pa.timestamp("us"), _ts),
            ("time_tra_ket_qua_xn", pa.timestamp("us"), _ts),
            ("time_ra_ylenh", pa.timestamp("us"), _ts),
            ("time_thanh_toan", pa.timestamp("us"), _ts),
            ("time_xuat_thuoc", pa.timestamp("us"), _ts),
            ("time_hoan_thanh", pa.timestamp("us"), _ts),
        ],
    },
    # ── Nội trú & giường bệnh (M02) ───────────────────────────────────────────
    "dim_giuong_benh": {
        "key": "ma_giuong_benh",
        "cols": [
            ("ma_giuong_benh", pa.string(), _str),
            ("ma_buong", pa.string(), _str),
            ("loai_giuong", pa.string(), _str),
            ("is_su_dung", pa.bool_(), _bool),   # giường đang có người nằm?
        ],
    },
    "dim_date": {
        "key": "ngay_key",
        "cols": [
            ("ngay_key", pa.int32(), _int),          # YYYYMMDD
            ("ngay_day_du", pa.date32(), _date),
            ("ngay", pa.int32(), _int),
            ("thang", pa.int32(), _int),
            ("quy", pa.int32(), _int),
            ("nam", pa.int32(), _int),
            ("thu_trong_tuan", pa.string(), _str),
            ("is_cuoi_tuan", pa.bool_(), _bool),
            ("is_ngay_le", pa.bool_(), _bool),
        ],
    },
    "dim_loai_su_kien_giuong": {
        "key": "loai_su_kien_giuong_id",
        "cols": [
            ("loai_su_kien_giuong_id", pa.int32(), _int),
            ("ten_loai_su_kien_giuong", pa.string(), _str),   # Gán/Đổi/Giải phóng
        ],
    },
    "dim_trang_thai_dt": {
        "key": "trang_thai_dt_id",
        "cols": [
            ("trang_thai_dt_id", pa.int32(), _int),
            ("ten_trang_thai_dt", pa.string(), _str),
        ],
    },
    "fact_dieu_tri": {
        "key": "luot_dieu_tri_id",           # GRAIN = 1 lần nằm viện
        "cols": [
            ("luot_dieu_tri_id", pa.int64(), _int),
            ("ma_benh_nhan", pa.string(), _str),
            ("ma_phong_ban", pa.string(), _str),
            ("ma_bac_si_dt", pa.string(), _str),
            ("ma_giuong_benh", pa.string(), _str),
            ("time_nhap_vien_dt", pa.timestamp("us"), _ts),
            ("trang_thai", pa.int32(), _int),   # FK -> dim_trang_thai_dt (0 xuất viện · 1 đang ĐT)
            ("time_ra_vien", pa.timestamp("us"), _ts),
            ("so_ngay_dt", pa.float64(), _float),
            ("is_nguy_kich", pa.bool_(), _bool),   # cờ ca nguy kịch (chỉ khi còn nằm)
        ],
    },
    "fact_giuong_thay_doi": {
        "key": "thay_doi_giuong_id",         # GRAIN = 1 sự kiện gán/đổi/giải phóng
        "cols": [
            ("thay_doi_giuong_id", pa.int64(), _int),
            ("luot_dieu_tri_id", pa.int64(), _int),
            ("ma_benh_nhan", pa.string(), _str),
            ("loai_su_kien_giuong_id", pa.int32(), _int),
            ("ma_phong_ban", pa.string(), _str),
            ("ma_giuong_benh", pa.string(), _str),
            ("time_bat_dau_nam", pa.timestamp("us"), _ts),
            ("time_ket_thuc_nam", pa.timestamp("us"), _ts),   # NULL nếu đang nằm
            ("so_ngay_dt", pa.float64(), _float),
            ("reason", pa.string(), _str),
        ],
    },
    "fact_giuong_hang_ngay_snapshot": {
        "key": "snapshot_key",               # GRAIN = 1 giường × 1 ngày
        "cols": [
            ("snapshot_key", pa.int64(), _int),
            ("ngay_key", pa.int32(), _int),
            ("ma_giuong_benh_key", pa.string(), _str),
            ("ma_phong_ban", pa.string(), _str),
            ("da_su_dung_flag", pa.bool_(), _bool),
            ("ma_benh_nhan_key", pa.string(), _str),
            ("luot_dieu_tri_id", pa.int64(), _int),           # NULL nếu giường trống
            ("so_gio_su_dung", pa.float64(), _float),
        ],
    },
}


# pyarrow → tên kiểu Trino, chỉ dùng để in câu ALTER gợi ý khi tự tiến hoá thất bại.
_TRINO_TYPE = {
    "string": "varchar", "bool": "boolean", "int32": "integer", "int64": "bigint",
    "double": "double", "date32[day]": "date", "timestamp[us]": "timestamp(6)",
}


def _target_schema(spec) -> "pa.Schema":
    """Schema MÀ TA MUỐN bảng có, dựng từ TABLE_SPECS + cột _meta."""
    return pa.schema([pa.field(n, t, nullable=True) for n, t, _ in spec["cols"] + _META])


def _evolve_schema(catalog, ident, tbl, spec):
    """Thêm vào bảng Iceberg những cột đã khai trong TABLE_SPECS mà bảng chưa có.

    BẮT BUỘC PHẢI CÓ, không phải tiện ích: `_build_arrow` lặp theo schema THẬT của
    bảng, nên một cột mới thêm vào TABLE_SPECS mà bảng chưa có sẽ bị BỎ QUA LẶNG
    LẼ — ingest vẫn trả `silver: ok`, Trino vẫn không thấy cột, và không có lỗi
    nào để lần ra. `_ensure_table` chỉ tạo bảng lúc chưa tồn tại nên nó không cứu
    được trường hợp này.

    Iceberg thêm cột là thao tác METADATA: không viết lại file dữ liệu cũ, các
    dòng cũ đọc ra NULL cho cột mới. Chỉ THÊM — không đổi kiểu, không xoá cột,
    những việc đó phải làm tay và có cân nhắc.
    """
    have = {f.name for f in tbl.schema().fields}
    missing = [(n, t) for n, t, _ in spec["cols"] + _META if n not in have]
    if not missing:
        return tbl

    print(f"[ingest] {ident[1]}: thêm cột {[n for n, _ in missing]} vào schema Iceberg")
    try:
        with tbl.update_schema() as update:
            # union_by_name: chỉ bổ sung cột thiếu, không đụng cột đang có.
            update.union_by_name(_target_schema(spec))
    except Exception as e:
        ddl = ", ".join(
            f"ADD COLUMN {n} {_TRINO_TYPE.get(str(t), str(t))}" for n, t in missing
        )
        raise RuntimeError(
            f"Không tự thêm được cột {[n for n, _ in missing]} vào "
            f"iceberg.{NAMESPACE}.{ident[1]} ({e}). Chạy tay trên Trino rồi ingest lại: "
            f"ALTER TABLE iceberg.{NAMESPACE}.{ident[1]} {ddl};"
        ) from e

    # Load lại để chắc chắn cầm metadata sau commit, không dựa vào việc
    # update_schema() có sửa `tbl` tại chỗ hay không.
    return catalog.load_table(ident)


def _ensure_table(catalog, table, spec):
    """Load bảng (tiến hoá schema nếu TABLE_SPECS có cột mới), chưa có thì tạo tại
    LOCATION bucket HDOS. Trả về Table."""
    from pyiceberg.exceptions import NamespaceAlreadyExistsError, NoSuchTableError

    try:
        catalog.create_namespace(NAMESPACE)
    except NamespaceAlreadyExistsError:
        pass

    ident = (NAMESPACE, table)
    try:
        tbl = catalog.load_table(ident)
    except NoSuchTableError:
        return catalog.create_table(
            ident, schema=_target_schema(spec), location=f"s3://{BUCKET}/{NAMESPACE}/{table}"
        )
    return _evolve_schema(catalog, ident, tbl, spec)


def _build_arrow(tbl, spec, rows, meta):
    """Dựng pa.Table KHỚP schema thật của bảng (tránh lệch string/large_string...)."""
    arrow_schema = tbl.schema().as_arrow()
    convs = {n: c for n, _, c in spec["cols"]}
    arrays = []
    for field in arrow_schema:
        if field.name in convs:
            conv = convs[field.name]
            vals = [conv(r.get(field.name)) for r in rows]
        else:  # cột _meta: hằng cho cả lô
            vals = [meta.get(field.name)] * len(rows)
        arrays.append(pa.array(vals, type=field.type))
    return pa.Table.from_arrays(arrays, schema=arrow_schema)


def _dedup(rows, key):
    """Trong 1 lô, cùng khoá thì bản CUỐI thắng (khớp semantics 'mới nhất')."""
    seen = {}
    for r in rows:
        seen[r.get(key)] = r
    return list(seen.values())


def upsert_batch(table: str, rows: list[dict], meta: dict, retries: int = 5) -> dict:
    """Upsert 1 lô sang iceberg.hdos_silver.<table>. Ném exception nếu thất bại
    (bên gọi bọc try/except để KHÔNG làm hỏng request — raw đã ghi xong)."""
    from pyiceberg.exceptions import CommitFailedException
    from pyiceberg.expressions import In

    spec = TABLE_SPECS.get(table)
    if spec is None:
        return {"status": "skipped", "reason": f"chưa khai TABLE_SPECS cho '{table}'"}

    catalog = _catalog_singleton()
    key = spec["key"]
    key_conv = next(c for n, _, c in spec["cols"] if n == key)

    deduped = _dedup(rows, key)
    key_vals = [v for v in (key_conv(r.get(key)) for r in deduped) if v is not None]

    # overwrite có thể đụng commit của request song song → thử lại, mỗi lần LOAD LẠI
    # bảng để lấy snapshot mới nhất rồi mới ghi.
    last_err = None
    for _ in range(retries):
        tbl = _ensure_table(catalog, table, spec)
        arrow_tbl = _build_arrow(tbl, spec, deduped, meta)
        try:
            # overwrite = xoá dòng khớp filter + ghi df, trong 1 commit.
            # key_vals rỗng ⇒ In(...) là AlwaysFalse ⇒ chỉ append (bảng đang trống).
            tbl.overwrite(arrow_tbl, overwrite_filter=In(key, key_vals))
            return {"status": "ok", "table": f"{NAMESPACE}.{table}", "rows": len(deduped)}
        except CommitFailedException as e:
            last_err = e
    raise last_err
