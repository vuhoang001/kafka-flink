"""Đẩy 1 lô ingest thẳng từ raw → hdos_silver.hdos_silver.<table> (Parquet, PyIceberg).

Gọi NGAY trong request ingest, sau khi raw đã ghi xong. Vì thế API chạy phát là
dữ liệu vừa nằm ở `hdos-raw` (NDJSON append-only, để audit/replay) VỪA lên bảng
Iceberg có KIỂU (Parquet), query được luôn từ Trino:
`SELECT * FROM hdos_silver.hdos_silver.fact_kham_chua_benh`.
(Tên catalog phía Trino đọc từ HDOS_SILVER_SCHEMA — catalog `iceberg` cũ đã gỡ.)

Vì sao PyIceberg chứ không Spark: xử lý phải xảy ra TRONG request (đồng bộ) —
không thể bật Spark job mỗi lần POST. PyIceberg đọc/ghi MinIO qua pyarrow, không
cần JVM. (Repo đã gỡ hẳn Spark từ 27/07/2026, xem README.)

CATALOG = Polaris trên máy .66 (từ 27/07/2026). Trước đó là `iceberg-rest` +
Postgres chạy local ở .60; cả hai đã gỡ — không còn service stateful nào ở .60.
Dữ liệu vốn đã nằm trên MinIO .66 nên việc chuyển catalog KHÔNG di chuyển file nào,
chỉ đổi chỗ giữ "sổ đăng ký". Xem `_catalog_singleton` và `tools/register_silver_to_polaris.py`.

Ghi vào BUCKET RIÊNG `hdos-warehouse` (không phải warehouse gốc mà catalog khai
báo): catalog bỏ qua location của namespace nên phải ép LOCATION cho TỪNG bảng —
xem `_ensure_table` bên dưới.

KHỬ TRÙNG (điểm sống còn): raw là append-only, bắn lại một lô = nhân đôi dòng. Nên
KHÔNG append mù. Mỗi lô: dedup trong lô theo khoá tự nhiên (bản cuối thắng), rồi
`overwrite(df, In(khoa, [các khoá trong lô]))` — xoá đúng các khoá đó rồi ghi bản
mới, trong MỘT commit. Bắn lại cùng khoá ⇒ cập nhật, không nhân đôi.
"""

import os
from datetime import date, datetime

import pyarrow as pa

BUCKET = os.environ.get("MINIO_BUCKET_HDOS", "hdos-warehouse")
NAMESPACE = os.environ.get("INGEST_SILVER_NAMESPACE", "hdos_silver")
# Tên catalog phía TRINO (query/trino/etc/catalog/<tên>.properties) — chỉ dùng để
# in câu ALTER TABLE gợi ý khi schema evolution thất bại. Không phải catalog
# PyIceberg đang ghi (cái đó là INGEST_CATALOG_NAME trong Polaris).
_TRINO_CATALOG = os.environ.get("HDOS_SILVER_SCHEMA", "hdos_silver.hdos_silver").split(".")[0]

# Catalog `hdos_silver` trên Polaris .66 có base = s3://hdos-warehouse/ (đã xác
# minh qua /v1/config). Với namespace `hdos_silver`, Polaris tự suy ra đường bảng
# = s3://hdos-warehouse/hdos_silver/<bảng> — TRÙNG layout 12 bảng cũ. Nên KHÔNG
# cần ép LOCATION, và không ép thì tránh luôn rủi ro Polaris từ chối location
# "phi cấu trúc". Chỉ bật lại (=1) nếu base của catalog bị đổi sâu hơn.
EXPLICIT_LOCATION = os.environ.get("INGEST_SILVER_EXPLICIT_LOCATION", "0") == "1"

_catalog = None


def _catalog_singleton():
    """RestCatalog trỏ Polaris (.66) + MinIO (.66). Khởi tạo lazy, dùng lại.

    KHÁC iceberg-rest ở 3 điểm, sai một cái là không kết nối được:
      * `warehouse` là TÊN CATALOG trong Polaris (vd "hdos_silver"), KHÔNG phải
        đường dẫn `s3://bucket/`.
      * Phải có `credential` (client_id:secret) — Polaris bắt OAuth2, không mở như
        iceberg-rest. PyIceberg tự lấy token ở `{uri}/v1/oauth/tokens`.
      * `scope` phải là PRINCIPAL_ROLE:ALL.

    KHÔNG dùng lại biến ICEBERG_REST_URI: Trino đọc chung biến đó cho catalog
    `iceberg` của nó, đổi một chỗ là hỏng chỗ kia. Ingest có biến riêng.

    Credential vending không dùng được với MinIO (đã kiểm chứng — Polaris chỉ vend
    endpoint/region, không vend key), nên vẫn phải cầm static key S3 bên dưới.
    """
    global _catalog
    if _catalog is None:
        from pyiceberg.catalog.rest import RestCatalog

        uri = os.environ.get("INGEST_CATALOG_URI")
        catalog_name = os.environ.get("INGEST_CATALOG_NAME", "hdos_silver")
        credential = os.environ.get("INGEST_CATALOG_CREDENTIAL")
        if not uri or not credential:
            raise RuntimeError(
                "Thiếu INGEST_CATALOG_URI / INGEST_CATALOG_CREDENTIAL — ingest cần "
                "catalog Polaris trên .66. Xem .env.example."
            )

        _catalog = RestCatalog(
            catalog_name,
            **{
                "uri": uri,
                "warehouse": catalog_name,
                "credential": credential,
                "scope": os.environ.get("INGEST_CATALOG_SCOPE", "PRINCIPAL_ROLE:ALL"),
                "s3.endpoint": os.environ.get("MINIO_ENDPOINT", "http://192.168.100.66:9001"),
                "s3.access-key-id": os.environ.get("AWS_ACCESS_KEY_ID", ""),
                "s3.secret-access-key": os.environ.get("AWS_SECRET_ACCESS_KEY", ""),
                "s3.path-style-access": "true",
                "s3.region": os.environ.get("AWS_REGION", "us-east-1"),
                # TẮT credential vending. PyIceberg mặc định gắn header
                # X-Iceberg-Access-Delegation: vended-credentials (rest/__init__.py:773
                # dùng setdefault, nên đặt sẵn ở đây là đè được). Polaris + MinIO KHÔNG
                # vend được key → mọi lời gọi trả:
                #     "Credential vending was requested ... but no credentials are available"
                # Bẫy khó thấy: Polaris VẪN thực hiện thao tác rồi mới lỗi ở bước trả
                # credential — register_table báo lỗi nhưng bảng đã tạo xong. Client
                # cầm static key S3 bên trên nên không cần vending.
                "header.X-Iceberg-Access-Delegation": "",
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
            ("vai_tro", pa.string(), _str),     # "BS điều trị" / "BS đọc" / "KTV"
            ("khoa", pa.string(), _str),        # TÊN khoa (nhãn)
            ("ma_khoa", pa.string(), _str),     # MÃ khoa -> dim_phong_ban (để join)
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
    # ── Cận lâm sàng: xét nghiệm & chẩn đoán hình ảnh (CLS) ───────────────────
    #
    # decimal(18,4) bên spec → float64 ở đây, theo đúng tiền lệ so_ngay_dt /
    # so_gio_su_dung. Đây là ngưỡng lâm sàng dùng để SO SÁNH chứ không cộng dồn
    # tiền, nên sai số float không thành vấn đề; cần chính xác tuyệt đối thì đổi
    # sang pa.decimal128(18, 4) và viết converter riêng (_float đang trả float).
    "dim_nhom_xn": {
        "key": "ma_nhom_xn",
        "cols": [
            ("ma_nhom_xn", pa.string(), _str),
            ("ten_nhom_xn", pa.string(), _str),        # Huyết học / Sinh hóa / Vi sinh
            ("tat_tieu_chuan_phut", pa.int32(), _int),
        ],
    },
    "dim_xet_nghiem": {
        "key": "ma_dv_xn",
        "cols": [
            ("ma_dv_xn", pa.string(), _str),
            ("ten_xn", pa.string(), _str),
            ("ma_nhom_xn", pa.string(), _str),         # -> dim_nhom_xn
            ("don_vi", pa.string(), _str),
            ("ref_low", pa.float64(), _float),         # khoảng tham chiếu bình thường
            ("ref_high", pa.float64(), _float),
        ],
    },
    "dim_nguong_critical": {
        # PK trùng FK sang dim_xet_nghiem, nhưng tên cột LỆCH (ma_xn vs ma_dv_xn)
        # — giữ theo spec partner, join phải viết tay.
        "key": "ma_xn",
        "cols": [
            ("ma_xn", pa.string(), _str),
            ("critical_low", pa.float64(), _float),    # ngưỡng nguy kịch, rộng hơn ref_*
            ("critical_high", pa.float64(), _float),
            ("don_vi", pa.string(), _str),
        ],
    },
    "dim_nhom_dv_cdha": {
        "key": "ma_nhom_dv_cdha",
        "cols": [
            ("ma_nhom_dv_cdha", pa.string(), _str),
            ("ten_nhom_dv_cdha", pa.string(), _str),   # CT / MRI / X-quang
        ],
    },
    "dim_dich_vu_cdha": {
        "key": "ma_dv_cdha",
        "cols": [
            ("ma_dv_cdha", pa.string(), _str),
            ("ten_dv_cdha", pa.string(), _str),
            ("ma_modality", pa.string(), _str),        # -> dim_nhom_dv_cdha.ma_nhom_dv_cdha
            ("tat_tieu_chuan_phut", pa.int32(), _int),
        ],
    },
    "dim_trang_thai_cls": {
        # Một cột khoá cho CẢ XN lẫn CĐHA ⇒ mã phải duy nhất toàn bảng. Partner
        # dùng lại mã giữa 2 loại thì upsert đè mất dòng — khi đó đổi sang khoá
        # ghép (ma_trang_thai, loai).
        "key": "ma_trang_thai",
        "cols": [
            ("ma_trang_thai", pa.string(), _str),
            ("ten_trang_thai", pa.string(), _str),
            ("loai", pa.string(), _str),               # XN / CĐHA
        ],
    },
    "dim_time": {
        # HHMM dạng SỐ (1430). Gửi "0930" kiểu chuỗi thì _int ra 930 — lệch khung giờ.
        "key": "time_key",
        "cols": [
            ("time_key", pa.int32(), _int),
            ("gio", pa.int32(), _int),
            ("phut", pa.int32(), _int),
            ("khung_gio", pa.string(), _str),   # vd "Ca chiều"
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
    "fact_ket_qua_xn": {
        "key": "id_kq_xn",                   # GRAIN = 1 kết quả XN
        "cols": [
            ("id_kq_xn", pa.int64(), _int),
            ("ma_benh_nhan", pa.string(), _str),
            ("ma_xn", pa.string(), _str),              # -> dim_xet_nghiem.ma_dv_xn
            ("ma_bs_dieu_tri", pa.string(), _str),     # -> dim_nhan_vien
            ("ma_khoa_cd", pa.string(), _str),         # -> dim_phong_ban
            ("ma_trang_thai_cls", pa.string(), _str),  # -> dim_trang_thai_cls
            ("date_key_chi_dinh", pa.int32(), _int),   # -> dim_date
            ("date_key_tra_kq", pa.int32(), _int),
            ("ma_mau", pa.string(), _str),             # degenerate: barcode mẫu
            ("ma_phieu_cd", pa.string(), _str),        # degenerate: phiếu chỉ định
            ("gia_tri_so", pa.float64(), _float),      # định lượng
            ("gia_tri_text", pa.string(), _str),       # định tính (Dương tính…)
            ("don_vi", pa.string(), _str),
            ("ref_low", pa.float64(), _float),         # snapshot ngưỡng lúc trả KQ
            ("ref_high", pa.float64(), _float),
            ("critical_low", pa.float64(), _float),
            ("critical_high", pa.float64(), _float),
            ("is_critical", pa.bool_(), _bool),
            ("is_abnormal", pa.bool_(), _bool),
            ("t_chi_dinh", pa.timestamp("us"), _ts),
            ("t_lay_mau", pa.timestamp("us"), _ts),    # t0 — bắt đầu TAT
            ("t_thuc_hien", pa.timestamp("us"), _ts),
            ("t_tra_kq", pa.timestamp("us"), _ts),     # kết thúc TAT
            ("tat_phut", pa.int32(), _int),            # bên gửi tính sẵn
        ],
    },
    "fact_cdha": {
        "key": "id_cdha",                    # GRAIN = 1 ca chẩn đoán hình ảnh
        "cols": [
            ("id_cdha", pa.int64(), _int),
            ("ma_benh_nhan", pa.string(), _str),
            ("ma_dv_cdha", pa.string(), _str),         # -> dim_dich_vu_cdha
            ("ma_modality", pa.string(), _str),        # -> dim_nhom_dv_cdha
            ("ma_bs_doc", pa.string(), _str),          # -> dim_nhan_vien
            ("ma_khoa_cd", pa.string(), _str),         # -> dim_phong_ban
            ("ma_trang_thai", pa.string(), _str),      # -> dim_trang_thai_cls
            ("date_key_chi_dinh", pa.int32(), _int),
            ("date_key_tra_kq", pa.int32(), _int),
            ("ma_phieu_cd", pa.string(), _str),
            ("accession_number", pa.string(), _str),   # Accession DICOM
            ("t_chi_dinh", pa.timestamp("us"), _ts),
            ("t_thuc_hien", pa.timestamp("us"), _ts),
            ("t_tra_kq", pa.timestamp("us"), _ts),
            ("tat_phut", pa.int32(), _int),
        ],
    },
    # ── Phẫu thuật & gây mê (M04) ─────────────────────────────────────────────
    #
    # `dim_date` KHÔNG khai lại — bản M02 ở trên dùng chung.
    "dim_phong_mo": {
        "key": "ma_phong_mo",
        "cols": [
            ("ma_phong_mo", pa.string(), _str),
            ("ten_phong_mo", pa.string(), _str),
        ],
    },
    "dim_dich_vu": {
        # Danh mục dịch vụ PHẪU THUẬT. Tên bảng không có hậu tố (theo mockgen của
        # partner) nên dễ lẫn với dim_dich_vu_cdha ở trên — đọc PK để phân biệt.
        "key": "ma_dv_phau_thuat",
        "cols": [
            ("ma_dv_phau_thuat", pa.string(), _str),
            ("ten_dv_phau_thuat", pa.string(), _str),
            ("time_tieu_chuan_phau_thuat", pa.int32(), _int),   # ngưỡng phút chuẩn
        ],
    },
    "dim_trang_thai_phong_mo": {
        "key": "ma_trang_thai_phong_mo",
        "cols": [
            ("ma_trang_thai_phong_mo", pa.int32(), _int),   # 1 Vệ sinh · 2 Sẵn sàng · 3 Đang mổ
            ("ten_trang_thai_phong_mo", pa.string(), _str),
        ],
    },
    "dim_dvt": {
        # Đơn vị tính của dim_vat_tu / fact_vat_tu_phau_thuat. Danh mục ĐÓNG 3 mã.
        "key": "dvt_ma",
        "cols": [
            ("dvt_ma", pa.string(), _str),
            ("dvt_ten", pa.string(), _str),
        ],
    },
    "dim_vat_tu": {
        # Vật tư THẤY TRONG CA MỔ, không phải danh mục kho đầy đủ (đó là M07).
        "key": "ma_vat_tu",
        "cols": [
            ("ma_vat_tu", pa.string(), _str),
            ("ten_vat_tu", pa.string(), _str),
            ("nhom_vat_tu", pa.string(), _str),     # Dụng cụ / Tiêu hao / Cấy ghép
            ("dvt_ma", pa.string(), _str),          # -> dim_dvt
        ],
    },
    "dim_tai_bien": {
        # Mã 0 = "Không" ⇒ mọi ca đều có giá trị. Tỷ lệ tai biến đếm `<> 0`,
        # KHÔNG phải `IS NOT NULL`.
        "key": "ma_tt_tai_bien",
        "cols": [
            ("ma_tt_tai_bien", pa.int32(), _int),
            ("mo_ta_tt_tai_bien", pa.string(), _str),
        ],
    },
    "dim_tu_vong": {
        "key": "ma_tinh_trang_tv",       # cũng dùng mã 0 = "Không", đếm `<> 0`
        "cols": [
            ("ma_tinh_trang_tv", pa.int32(), _int),
            ("mo_ta_tinh_trang_tv", pa.string(), _str),
        ],
    },
    "fact_phau_thuat": {
        # GRAIN = 1 vật tư × 1 ca (bảng phẳng, đổi 28/07/2026). PK GHÉP
        # (ca_phau_thuat_id, ma_vtth_phong_mo) — `ca_vtth_id` do upsert tự dựng.
        # Ca không dùng vật tư ⇒ ma_vtth_phong_mo NULL ⇒ _compose_key trả None ⇒
        # dòng chỉ được append chứ không overwrite. Chấp nhận được: gửi lại ca đó
        # sẽ thêm dòng trùng, nên bên gửi phải điền một mã vật tư quy ước
        # (vd 'KHONG_DUNG') nếu muốn upsert sạch.
        "key": "ca_vtth_id",
        "key_parts": ("ca_phau_thuat_id", "ma_vtth_phong_mo"),
        "cols": [
            ("ca_vtth_id", pa.string(), _str),         # tự sinh: "<ca>_<ma_vtth>"
            ("ca_phau_thuat_id", pa.string(), _str),   # KHÔNG còn duy nhất (vd PT20260727-001)
            ("benh_nhan_ma", pa.string(), _str),       # -> dim_benh_nhan
            ("benh_nhan_ten", pa.string(), _str),
            ("ma_phong_ban", pa.string(), _str),       # -> dim_phong_ban
            ("ma_phong_mo", pa.string(), _str),        # -> dim_phong_mo
            # -> dim_dich_vu.ma_dv_phau_thuat — LỆCH TÊN, join phải viết tay.
            ("ma_dich_vu", pa.string(), _str),
            ("ten_dich_vu", pa.string(), _str),
            ("phuong_phap_pttt", pa.string(), _str),
            ("phuong_phap_vo_cam", pa.string(), _str),
            ("time_bat_dau_phau_thuat", pa.timestamp("us"), _ts),
            ("time_ket_thuc_phau_thuat", pa.timestamp("us"), _ts),   # NULL = đang mổ
            ("time_tieu_chuan_phau_thuat", pa.int32(), _int),        # snapshot ngưỡng phút
            ("ma_trang_thai_phong_mo", pa.int32(), _int),
            # Kíp mổ & kíp mê — đều -> dim_nhan_vien.ma_nhan_vien
            ("bac_si_pt", pa.string(), _str),
            ("phu_mo_1", pa.string(), _str),
            ("phu_mo_2", pa.string(), _str),
            ("bac_si_gay_me", pa.string(), _str),
            ("phu_me_1", pa.string(), _str),
            ("phu_me_2", pa.string(), _str),
            ("dieu_duong", pa.string(), _str),
            ("ma_tt_tai_bien", pa.int32(), _int),      # -> dim_tai_bien (0 = không)
            ("ma_tinh_trang_tv", pa.int32(), _int),    # -> dim_tu_vong (0 = không)
            ("ngay_key", pa.int32(), _int),            # -> dim_date
            # ── Vật tư tiêu hao — 3 cột làm bảng này thành PHẲNG ─────────────
            ("ma_vtth_phong_mo", pa.string(), _str),   # -> dim_vat_tu / dim_thuoc_vtyt
            ("dvt", pa.string(), _str),                # -> dim_dvt.dvt_ma
            ("so_luong_vtth", pa.float64(), _float),
        ],
    },
    "fact_vat_tu_phau_thuat": {
        # GRAIN = 1 dòng vật tư trên 1 ca mổ. KHÔNG có cột ngày: ngày lấy bằng
        # join sang fact_phau_thuat — chép sẵn xuống đây thì ca mổ vắt qua nửa
        # đêm sẽ lệch ngày với `ngay_key` của fact cha (cột đó được suy lại từ
        # timestamp sau khi seed tịnh tiến thời gian).
        "key": "vat_tu_ca_mo_id",
        "cols": [
            ("vat_tu_ca_mo_id", pa.string(), _str),    # vd PT20260727-001-01
            ("ca_phau_thuat_id", pa.string(), _str),   # -> fact_phau_thuat
            ("ma_vat_tu", pa.string(), _str),          # -> dim_vat_tu
            ("ten_vat_tu", pa.string(), _str),         # snapshot tên lúc dùng
            ("so_luong", pa.int32(), _int),
            ("dvt_ma", pa.string(), _str),             # -> dim_dvt (snapshot đơn vị)
        ],
    },
    "fact_pacs_storage": {
        # PK GHÉP (date_key, time_key) — máy upsert chỉ nhận khoá ĐƠN, nên
        # `key_parts` bảo upsert_batch tự dựng `snapshot_key` từ 2 cột này.
        # Bên gửi không cần gửi snapshot_key.
        "key": "snapshot_key",
        "key_parts": ("date_key", "time_key"),
        "cols": [
            ("snapshot_key", pa.string(), _str),       # tự sinh: "<date_key>_<time_key>"
            ("date_key", pa.int32(), _int),            # -> dim_date.ngay_key
            ("time_key", pa.int32(), _int),            # -> dim_time (CHƯA khai) — HHMM
            ("dung_luong_da_dung_gb", pa.float64(), _float),
            ("tong_dung_luong_gb", pa.float64(), _float),
            ("ty_le_su_dung", pa.float64(), _float),   # %, bên gửi tính sẵn
        ],
    },
    # ── Kho thuốc & VTYT (M07) ───────────────────────────────────────────────
    # Hai bảng phân nhóm là danh mục ĐÓNG 3 mã, nhưng vẫn đi qua ingest như mọi
    # bảng khác: mô tả nhóm là thứ bệnh viện sửa (đổi ngưỡng giá trị của A/B/C),
    # hard-code trong code thì mỗi lần sửa lại phải build lại image.
    "dim_phan_nhom_abc": {
        "key": "ma_nhom_ABC",
        "cols": [
            ("ma_nhom_ABC", pa.string(), _str),      # A | B | C
            ("mo_ta_nhom_ABC", pa.string(), _str),
        ],
    },
    "dim_phan_nhom_ven": {
        "key": "ma_nhom_VEN",
        "cols": [
            ("ma_nhom_VEN", pa.string(), _str),      # V | E | N
            ("mo_ta_nhom_VEN", pa.string(), _str),
        ],
    },
    "dim_kho": {
        "key": "ma_kho",
        "cols": [
            ("ma_kho", pa.string(), _str),
            ("ten_kho", pa.string(), _str),
        ],
    },
    "dim_thuoc_vtyt": {
        # Danh mục kho ĐẦY ĐỦ — khác `dim_vat_tu` (chỉ vật tư thấy trong ca mổ).
        "key": "ma_thuoc_vtyt",
        "cols": [
            ("ma_thuoc_vtyt", pa.string(), _str),    # T0001 / VT0402
            ("ten_thuoc_vtyt", pa.string(), _str),
            ("ten_hoat_chat", pa.string(), _str),    # NULL với VTYT / hoá chất
            ("ma_duong_dung", pa.string(), _str),    # mã BYT "1.01"
            ("duong_dung", pa.string(), _str),
            ("ham_luong", pa.string(), _str),
            ("so_dang_ky", pa.string(), _str),
            ("don_vi_tinh", pa.string(), _str),      # CHUỖI, không FK sang dim_dvt
            ("ma_nhom_byt", pa.string(), _str),
            ("phan_loai", pa.string(), _str),
            ("co_dau_thau", pa.bool_(), _bool),      # spec ghi TINYINT 1/0 → chuẩn hoá bool
            ("so_qd_thau", pa.string(), _str),
            ("so_luong_thau", pa.float64(), _float),
            ("don_gia_thau", pa.float64(), _float),
            # NGƯỠNG cảnh báo, không phải số đo. float vì spec khai numeric và có
            # đơn vị chia lẻ (0.5 chai) — ép int là mất phần thập phân, im lặng.
            ("sl_ton_min", pa.float64(), _float),
            ("ma_nhom_ABC", pa.string(), _str),      # -> dim_phan_nhom_abc
            ("ma_nhom_VEN", pa.string(), _str),      # -> dim_phan_nhom_ven
        ],
    },
    "fact_ton_kho_snapshot": {
        # PK GHÉP (ngay_key, ma_kho, ma_thuoc_vtyt, so_lo) — bảng thứ hai dùng
        # `key_parts` sau fact_pacs_storage. `id_ton_kho` do upsert_batch tự dựng,
        # bên gửi không cần gửi.
        #
        # Vì sao đủ 4 thành phần: cùng một lô của cùng một mã CÓ THỂ nằm ở hai kho
        # (kho chẵn + kho lẻ), nên thiếu `ma_kho` là hai dòng đè nhau và tổng tồn
        # tụt mất một nửa mà không có lỗi nào báo.
        "key": "id_ton_kho",
        "key_parts": ("ngay_key", "ma_kho", "ma_thuoc_vtyt", "so_lo"),
        "cols": [
            ("id_ton_kho", pa.string(), _str),       # tự sinh: "<ngay>_<kho>_<ma>_<lo>"
            ("ngay_key", pa.int32(), _int),          # -> dim_date.ngay_key — NGÀY CHỐT
            ("ma_thuoc_vtyt", pa.string(), _str),    # -> dim_thuoc_vtyt
            ("ma_kho", pa.string(), _str),           # -> dim_kho
            ("so_lo", pa.string(), _str),
            ("han_su_dung", pa.date32(), _date),     # hạn của LÔ, không phải của mã
            ("sl_ton_kho", pa.float64(), _float),    # tồn của (lô × kho) tại ngày chốt
        ],
    },
    # ── Chất lượng & An toàn người bệnh (M10) ─────────────────────────────────
    #
    # Khoá của 6 dim là MÃ NGHIỆP VỤ, không phải `id_*` tự tăng của bên gửi — lý
    # do đầy đủ ở khối chú thích M10 trong `schemas.py`. Cột `id_*` vẫn khai để
    # không mất dữ liệu, nhưng không truy vấn nào join bằng nó.
    "dim_loai_su_co": {
        "key": "ma_loai_su_co",
        "cols": [
            ("id_loai_su_co", pa.int32(), _int),
            ("ma_loai_su_co", pa.string(), _str),        # NC0 | NC1 | NC2 | NC3
            ("loai_su_co_decs", pa.string(), _str),      # spec ghi "decs" — giữ nguyên
        ],
    },
    "dim_trang_thai_rca": {
        # PK tên `ma_trang_thai`, còn FK bên fact tên `ma_trang_thai_RCA` — LỆCH
        # TÊN theo spec, join phải viết tay (đúng kiểu ma_xn ↔ ma_dv_xn của M03).
        "key": "ma_trang_thai",
        "cols": [
            ("ma_trang_thai", pa.string(), _str),
            ("mo_ta_trang_thai_RCA", pa.string(), _str),
            ("la_da_dong", pa.bool_(), _bool),           # True = trạng thái CUỐI (đã đóng hồ sơ)
        ],
    },
    "dim_phan_tieu_chi_cl": {
        "key": "ma_phan",
        "cols": [
            ("id_phan_tieu_chi", pa.int32(), _int),
            ("ma_phan", pa.string(), _str),              # A | B | C | D | E
            ("ten_phan", pa.string(), _str),
            ("so_tieu_chi", pa.int32(), _int),           # 19 | 14 | 35 | 11 | 4
        ],
    },
    "dim_tieu_chi_chat_luong": {
        "key": "ma_tieu_chi",
        "cols": [
            ("id_tieu_chi", pa.int32(), _int),
            ("ma_tieu_chi", pa.string(), _str),          # A1.1 / C10.2 / E2.1
            ("ten_tieu_chi", pa.string(), _str),
            ("ma_phan", pa.string(), _str),              # -> dim_phan_tieu_chi_cl
            ("ma_chuong", pa.string(), _str),            # A1 / C10 — cấp giữa phần và tiêu chí
            ("ten_chuong", pa.string(), _str),
            # THANG ĐIỂM, không phải số đo. Giao diện đọc từ đây thay vì hard-code 5.
            ("diem_toi_da", pa.int32(), _int),
            ("phien_ban_bo_tieu_chi", pa.string(), _str),
            ("la_tieu_chi_dac_thu", pa.bool_(), _bool),  # True = 4 tiêu chí phần E
        ],
    },
    "dim_ky_danh_gia": {
        # Dùng CHUNG cho quý (83 tiêu chí) và tháng (KSNK) — `ma_ky` duy nhất toàn
        # bảng vì "2026-Q2" và "2026-M07" không bao giờ đụng nhau.
        "key": "ma_ky",
        "cols": [
            ("id_ky_danh_gia", pa.int32(), _int),
            ("ma_ky", pa.string(), _str),                # 2026-Q2 | 2026-M07
            ("ten_ky", pa.string(), _str),
            ("loai_ky", pa.string(), _str),              # THANG | QUY | NUA_NAM | NAM
            ("nam", pa.int32(), _int),
            # Thứ tự TRONG NĂM. Sắp kỳ bằng (nam, so_ky) là phép so số; cắt chuỗi
            # `ma_ky` thì đổi quy ước đặt mã một lần là hỏng thứ tự "kỳ trước".
            ("so_ky", pa.int32(), _int),
            ("ngay_bat_dau", pa.date32(), _date),
            ("ngay_ket_thuc", pa.date32(), _date),
        ],
    },
    "dim_chi_tieu_ksnk": {
        "key": "ma_chi_tieu_ksnk",
        "cols": [
            ("id_chi_tieu_ksnk", pa.int32(), _int),
            ("ma_chi_tieu_ksnk", pa.string(), _str),     # CLABSI|CAUTI|VAP|SSI|HAI_CHUNG|VST
            ("ten_chi_tieu_ksnk", pa.string(), _str),
            ("nhom_chi_tieu", pa.string(), _str),        # THIET_BI | PHAU_THUAT | TUAN_THU
            ("ten_tu_so", pa.string(), _str),
            ("ten_mau_so", pa.string(), _str),
            ("he_so_quy_doi", pa.int32(), _int),         # 1000 (ngày-thiết bị) | 100 (lượt)
            ("don_vi_tinh", pa.string(), _str),
            ("nguong_khuyen_cao_who", pa.float64(), _float),
            ("nguong_noi_bo", pa.float64(), _float),     # ưu tiên hơn ngưỡng WHO nếu có
            # THAP_TOT | CAO_TOT. Thiếu cột này là giao diện tô màu NGƯỢC cho VST.
            ("chieu_tot", pa.string(), _str),
        ],
    },
    "fact_su_co_y_khoa": {
        "key": "id_su_co",                               # degenerate, vd "SC-26-0041"
        "cols": [
            ("id_su_co", pa.string(), _str),
            ("phan_loai_su_co", pa.string(), _str),      # "Sự cố" | "Near-miss" (NC0)
            ("ma_loai_su_co", pa.string(), _str),        # -> dim_loai_su_co
            # LỆCH TÊN với PK của dim (`ma_trang_thai`) — theo spec. SQL viết
            # `f.ma_trang_thai_rca` chữ thường, KHÔNG bọc nháy kép.
            ("ma_trang_thai_RCA", pa.string(), _str),
            ("ma_phong_ban", pa.string(), _str),         # -> dim_phong_ban
            ("mo_ta_su_co", pa.string(), _str),          # KHÁC dim_loai_su_co.loai_su_co_decs
            ("time_ghi_nhan_su_co", pa.timestamp("us"), _ts),
            ("time_deadline_xu_ly", pa.timestamp("us"), _ts),
        ],
    },
    "fact_danh_gia_tieu_chi_chat_luong": {
        # PK GHÉP theo đúng GRAIN spec tuyên bố. Mẫu file import của phòng QLCL
        # KHÔNG có cột id — bắt họ tự cấp id là chắc chắn sai.
        "key": "id_ket_qua_danh_gia",
        "key_parts": ("ma_ky", "ma_tieu_chi", "ma_phong_ban"),
        "cols": [
            ("id_ket_qua_danh_gia", pa.string(), _str),  # tự sinh: "<ky>_<tieu_chi>_<khoa>"
            ("ma_ky", pa.string(), _str),                # -> dim_ky_danh_gia (QUY)
            ("ma_tieu_chi", pa.string(), _str),          # -> dim_tieu_chi_chat_luong
            ("ma_phan", pa.string(), _str),              # -> dim_phan_tieu_chi_cl
            ("ma_phong_ban", pa.string(), _str),         # -> dim_phong_ban | 'TOAN_VIEN'
            # NULL = chưa đánh giá / không áp dụng. Đi cặp với `co_du_lieu`.
            ("diem_danh_gia", pa.float64(), _float),
            ("co_du_lieu", pa.bool_(), _bool),           # False → KHÔNG vào mẫu số trung bình
            ("ban_ghi_hieu_luc", pa.bool_(), _bool),     # False = bản ghi đã bị thay thế
            ("nguon_du_lieu", pa.string(), _str),        # TU_DONG|NHAP_STRUCTURED|KHAO_SAT
            ("ghi_chu", pa.string(), _str),
        ],
    },
    "fact_giam_sat_nhiem_khuan": {
        "key": "id_giam_sat",
        "key_parts": ("ma_ky", "ma_chi_tieu_ksnk", "ma_phong_ban"),
        "cols": [
            ("id_giam_sat", pa.string(), _str),          # tự sinh: "<ky>_<chi_tieu>_<khoa>"
            ("ma_ky", pa.string(), _str),                # -> dim_ky_danh_gia (THANG)
            ("ma_chi_tieu_ksnk", pa.string(), _str),     # -> dim_chi_tieu_ksnk
            ("ma_phong_ban", pa.string(), _str),         # -> dim_phong_ban | 'TOAN_VIEN'
            # TỬ SỐ và MẪU SỐ đều BẮT BUỘC — tỷ lệ là số phi cộng, chỉ có tỷ lệ thì
            # mọi con số tổng hợp lên toàn viện đều sai không sửa được.
            ("so_ca_nhiem_khuan", pa.int32(), _int),
            ("so_ngay_nguy_co", pa.int32(), _int),
            ("ty_le", pa.float64(), _float),             # bên gửi tính — CHỈ để đối chiếu
            ("nguong_ap_dung", pa.float64(), _float),
            ("dat_nguong", pa.bool_(), _bool),
            ("diem_danh_gia", pa.float64(), _float),     # điểm KSNK tự đánh giá (thang 5)
            ("ghi_chu", pa.string(), _str),
        ],
    },
    # ── Tài chính: doanh thu · viện phí · hồ sơ BHYT (M06) ───────────────────
    #
    # Sáu quyết định khác spec (bỏ surrogate · fact mang tên khoá của dim · fact
    # trỏ `luot_dieu_tri_id` thay vì khoá phiên bản SCD2 · thêm PK cho 4 fact ·
    # tên cột lấy theo bảng Fact chứ không theo SQL của spec · đổi tên
    # `dim_dich_vu` → `dim_dich_vu_vien_phi`) ghi đầy đủ ở khối M06 trong
    # `schemas.py`. KHÔNG khai lại `dim_date`/`dim_time`/`dim_benh_nhan`/
    # `dim_phong_ban`/`dim_nhan_vien` — dùng chung bản đã có.
    "dim_doi_tuong_thanh_toan": {
        # Danh mục ĐÓNG 4 dòng, id cố định do bên gửi ấn định — đây là ngoại lệ
        # duy nhất của M06 còn giữ khoá kiểu int (xem schemas.py).
        "key": "doi_tuong_key",
        "cols": [
            ("doi_tuong_key", pa.int32(), _int),         # 1..4
            ("ten_doi_tuong", pa.string(), _str),        # BHYT | Viện phí | Dịch vụ | BH tư nhân
            ("nhom", pa.string(), _str),                 # Có BH | Không BH
        ],
    },
    "dim_dich_vu_vien_phi": {
        # ⚠️ KHÔNG PHẢI `dim_dich_vu` — tên đó là danh mục dịch vụ PHẪU THUẬT của
        # M04. Đây là danh mục THU TIỀN của cả viện.
        "key": "ma_dich_vu",
        "cols": [
            ("ma_dich_vu", pa.string(), _str),           # mã nguồn HIS, vd XN001
            ("ten_dich_vu", pa.string(), _str),
            ("loai_dich_vu", pa.string(), _str),         # Khám|CLS|Thuốc|VT|Giường|PTTT
            # ĐƠN GIÁ NIÊM YẾT của danh mục. Giá thật của một lần chỉ định nằm ở
            # fact (snapshot) — danh mục sửa giá thì hoá đơn cũ vẫn giữ giá lúc đó.
            ("don_gia_chuan", pa.float64(), _float),
        ],
    },
    "dim_ma_benh_icd10": {
        "key": "ma_benh_ICD10",
        "cols": [
            # Viết hoa theo spec. Trino trả tên đã hạ chữ thường ⇒ SQL viết
            # `ma_benh_icd10`, KHÔNG bọc nháy kép (bài học `ma_nhom_ABC` bên M07).
            ("ma_benh_ICD10", pa.string(), _str),        # J18.9
            ("ma_benh_ICD10_ten", pa.string(), _str),
        ],
    },
    "dim_trang_thai_hs_bhyt": {
        "key": "ma_trang_thai_BHYT",
        "cols": [
            ("ma_trang_thai_BHYT", pa.string(), _str),   # CHAP_NHAN|TU_CHOI|DANG_XU_LY|CHUA_GUI
            ("mo_ta_trang_thai", pa.string(), _str),
            # Cột THÊM (spec không có), cùng vai trò `la_da_dong` của M10: phân đôi
            # "đã có kết quả BHXH" với "chưa" — mẫu số của denial rate & days in A/R.
            ("la_ket_qua_cuoi", pa.bool_(), _bool),
        ],
    },
    "dim_dot_dieu_tri": {
        # SCD2. KHOÁ GHÉP (luot_dieu_tri_id, hieu_luc_tu) — `dot_dieu_tri_key` do
        # upsert_batch tự dựng, bên gửi không cần gửi. Bảng thứ tư dùng key_parts.
        #
        # FACT KHÔNG TRỎ VÀO ĐÂY: fact mang `luot_dieu_tri_id` (khoá bền của đợt),
        # phiên bản nào áp dụng thì suy bằng mốc thời gian. Xem quyết định #3 ở
        # khối M06 trong schemas.py.
        "key": "dot_dieu_tri_key",
        "key_parts": ("luot_dieu_tri_id", "hieu_luc_tu"),
        "cols": [
            ("dot_dieu_tri_key", pa.string(), _str),     # tự sinh: "<luot>_<hieu_luc_tu>"
            ("luot_dieu_tri_id", pa.int64(), _int),      # -> fact_dieu_tri (M02)
            ("benh_nhan_key", pa.string(), _str),        # -> dim_benh_nhan.ma_benh_nhan
            ("ngay_vao", pa.date32(), _date),
            ("doi_tuong_key", pa.int32(), _int),         # -> dim_doi_tuong_thanh_toan (để JOIN)
            ("doi_tuong_hien_hanh", pa.string(), _str),  # nhãn snapshot, KHÔNG dùng để join
            ("hieu_luc_tu", pa.timestamp("us"), _ts),
            ("hieu_luc_den", pa.timestamp("us"), _ts),   # NULL = đang hiệu lực
            ("is_current", pa.bool_(), _bool),
        ],
    },
    "fact_chi_dinh_dich_vu": {
        # ⚠️ `thanh_tien` LÀ CHI PHÍ PHÁT SINH, KHÔNG PHẢI DOANH THU. Doanh thu chỉ
        # đến từ `fact_thu_ngan` (la_doanh_thu). Cộng hai bảng = đếm hai lần.
        # Hôm nay chưa endpoint nào đọc bảng này (spec: để lại phân tích giá thành).
        "key": "id_chi_dinh",
        "cols": [
            ("id_chi_dinh", pa.string(), _str),          # PK bên gửi, vd CD20260727-00001
            ("date_key", pa.int32(), _int),              # -> dim_date.ngay_key
            ("time_key", pa.int32(), _int),              # -> dim_time (HHMM)
            ("ma_benh_nhan", pa.string(), _str),         # -> dim_benh_nhan
            ("ma_dich_vu", pa.string(), _str),           # -> dim_dich_vu_vien_phi
            ("ma_phong_ban", pa.string(), _str),         # -> dim_phong_ban
            ("ma_nhan_vien", pa.string(), _str),         # -> dim_nhan_vien (người chỉ định)
            ("doi_tuong_key", pa.int32(), _int),         # -> dim_doi_tuong_thanh_toan
            ("luot_dieu_tri_id", pa.int64(), _int),      # -> fact_dieu_tri; NULL = ngoại trú
            ("so_luong", pa.float64(), _float),
            ("don_gia", pa.float64(), _float),           # snapshot đơn giá lúc chỉ định
            ("thanh_tien", pa.float64(), _float),
            ("trang_thai", pa.string(), _str),           # Đã thu | Chưa thu (degenerate)
        ],
    },
    "fact_thu_ngan": {
        # NGUỒN DOANH THU DUY NHẤT. `la_doanh_thu` là BOOLEAN — SQL viết
        # `WHERE f.la_doanh_thu`, KHÔNG `= 1` (Trino không so bool với số).
        #
        # Sáu cột tiền có quan hệ, đừng cộng bừa:
        #     thanh_tien = bhyt_tra + bh_tu_tra + bn_tra ;  bn_tra = bncct + bntt
        #
        # `bh_tu_tra` thêm 03/08/2026 — QUỸ BHYT ≠ BẢO HIỂM TƯ NHÂN (xem
        # `schemas.py: ThuNgan`). Cột này KHÔNG có trong dữ liệu đối tác và không có
        # ở dòng nạp trước ngày đó → mọi truy vấn phải `coalesce(bh_tu_tra, 0)`.
        # Bảng Iceberg đang chạy tự nhận cột mới qua `update_schema().union_by_name()`
        # ở cuối file, không cần ALTER tay.
        "key": "id_thu_ngan",
        "cols": [
            ("id_thu_ngan", pa.string(), _str),          # PK bên gửi, vd TN20260727-00001
            ("date_key", pa.int32(), _int),              # -> dim_date.ngay_key (ngày thu)
            ("time_key", pa.int32(), _int),              # -> dim_time — nguồn biểu đồ theo giờ
            ("ma_benh_nhan", pa.string(), _str),
            ("ma_dich_vu", pa.string(), _str),           # NULL với phiếu tạm ứng
            ("ma_phong_ban", pa.string(), _str),
            ("ma_nhan_vien", pa.string(), _str),         # người thu
            ("doi_tuong_key", pa.int32(), _int),
            ("luot_dieu_tri_id", pa.int64(), _int),      # NULL = ngoại trú
            ("time_vao_vien", pa.timestamp("us"), _ts),
            ("time_ra_vien", pa.timestamp("us"), _ts),   # spec ghi "time_ra vien" — lỗi gõ
            ("so_phieu", pa.string(), _str),             # degenerate, vd PT-2026-04511
            ("loai_phieu", pa.string(), _str),           # Thu tiền|Tạm ứng|Hoàn ứng|Miễn giảm
            ("thanh_tien", pa.float64(), _float),
            ("bhyt_tra", pa.float64(), _float),          # QUỸ BHYT chi trả
            ("bh_tu_tra", pa.float64(), _float),         # BẢO HIỂM TƯ NHÂN chi trả
            ("bn_tra", pa.float64(), _float),
            ("bncct", pa.float64(), _float),             # bệnh nhân cùng chi trả
            ("bntt", pa.float64(), _float),              # bệnh nhân tự trả
            ("la_doanh_thu", pa.bool_(), _bool),         # cờ ghi nhận doanh thu (dẫn xuất, lưu tường minh)
        ],
    },
    "fact_ra_soat_ho_so_bhyt": {
        # ACCUMULATING SNAPSHOT — dòng được CẬP NHẬT dần theo tiến độ hồ sơ (đối
        # soát → gửi → nhận kết quả). Upsert theo `ma_ho_so` chính là thứ làm việc
        # đó chạy được; đổi sang append là mỗi lần cập nhật thêm một dòng.
        "key": "ma_ho_so",
        "cols": [
            ("ma_ho_so", pa.string(), _str),             # PK, vd BHYT-26-0841
            ("ma_benh_nhan", pa.string(), _str),
            ("ma_phong_ban", pa.string(), _str),
            # -> dim_ma_benh_icd10.ma_benh_ICD10 — LỆCH TÊN có chủ ý (vai trò "bệnh chính").
            ("ma_benh_chinh", pa.string(), _str),
            ("doi_tuong_key", pa.int32(), _int),
            ("ma_nhan_vien", pa.string(), _str),         # người giám định
            ("luot_dieu_tri_id", pa.int64(), _int),
            ("time_vao_vien", pa.timestamp("us"), _ts),
            ("time_ra_vien", pa.timestamp("us"), _ts),
            ("tong_chi", pa.float64(), _float),
            ("bhxh_de_nghi_tt", pa.float64(), _float),   # spec SQL gọi so_tien_de_nghi
            ("bn_tu_tra", pa.float64(), _float),
            ("kq_ra_soat", pa.string(), _str),           # OK | Cần sửa (RPA nội bộ)
            # Chỉ có giá trị khi kq_ra_soat <> 'OK'. Card "Sai lệch RPA" phải giữ
            # đúng điều kiện đó, không cộng trần cả cột.
            ("so_tien_rui_ro", pa.float64(), _float),
            ("loi_RPA", pa.string(), _str),
            ("de_xuat", pa.string(), _str),
            ("time_doi_soat", pa.timestamp("us"), _ts),
            ("time_gui_ho_so", pa.timestamp("us"), _ts),      # t0 của Days in A/R
            ("lan_nop_dau", pa.bool_(), _bool),               # True = lần đầu (clean claim)
            ("trang_thai_hien_tai", pa.string(), _str),       # -> dim_trang_thai_hs_bhyt
            ("time_BHXH_tra_ket_qua", pa.timestamp("us"), _ts),  # t1; NULL khi CHƯA GỬI
        ],
    },
    "fact_ke_hoach_doanh_thu": {
        # KHOÁ GHÉP (thang_key, ma_phong_ban) — `id_ke_hoach` do upsert_batch tự
        # dựng. Không có khoá thì nhập lại kế hoạch tháng là cộng thêm một bản và
        # mọi "% kế hoạch" tụt một nửa.
        #
        # `thang_key` là YYYYMM (202607), KHÔNG phải ngay_key YYYYMMDD — `dim_date`
        # khoá theo ngày nên không join thẳng được; nối bằng `nam * 100 + thang`.
        "key": "id_ke_hoach",
        "key_parts": ("thang_key", "ma_phong_ban"),
        "cols": [
            ("id_ke_hoach", pa.string(), _str),          # tự sinh: "<thang>_<khoa>"
            ("thang_key", pa.int32(), _int),             # YYYYMM
            ("ma_phong_ban", pa.string(), _str),         # -> dim_phong_ban
            ("ke_hoach_doanh_thu", pa.float64(), _float),
        ],
    },

    # ── Nhân sự & Credentialing (M09) ───────────────────────────────────────
    # Bốn dim + ba fact. `dim_nhan_vien` / `dim_phong_ban` / `dim_date` /
    # `dim_time` dùng chung bản đã khai ở trên, không khai lại.
    "dim_loai_chung_chi": {
        "key": "ma_loai",
        "cols": [
            ("ma_loai", pa.string(), _str),              # CCHN | ACLS | BLS | …
            ("ten_loai", pa.string(), _str),
        ],
    },
    "dim_trang_thai_lam_viec": {
        # `la_vang_mat` là CỜ PHÂN LOẠI, không phải nhãn: card "Đang nghỉ/phép"
        # đếm theo cột này thay vì so danh sách chuỗi trong code. "Đào tạo (CME)"
        # và "Công tác" KHÔNG phải vắng mặt — người đó vẫn đang làm việc cho viện.
        "key": "ma_trang_thai",
        "cols": [
            ("ma_trang_thai", pa.string(), _str),        # TT01..TT10
            ("ten_trang_thai", pa.string(), _str),
            ("la_vang_mat", pa.bool_(), _bool),
        ],
    },
    "dim_ca_truc": {
        # `gio_ket_thuc` < `gio_bat_dau` nghĩa là ca QUA ĐÊM (22:00–06:00). Giữ
        # kiểu chuỗi 'HH:MM' chứ không pa.time32: hai cột này chỉ để hiện nhãn ca
        # trên màn hình, chưa phép tính nào trừ chúng cho nhau.
        "key": "ma_ca_truc",
        "cols": [
            ("ma_ca_truc", pa.string(), _str),           # CA_SANG | CA_CHIEU | CA_DEM
            ("ten_ca", pa.string(), _str),
            ("gio_bat_dau", pa.string(), _str),          # 'HH:MM'
            ("gio_ket_thuc", pa.string(), _str),         # nhỏ hơn giờ đầu = qua đêm
        ],
    },
    "dim_chung_chi_hanh_nghe": {
        # GRAIN = 1 tờ chứng chỉ của 1 người (một người có nhiều tờ).
        #
        # `ngay_het_han` NULL = VÔ THỜI HẠN, không phải "chưa biết" — dòng đó phải
        # bị LOẠI khỏi cảnh báo 90 ngày chứ không rơi vào nhóm quá hạn.
        # `co_con_hieu_luc` là cờ THU HỒI/ĐÌNH CHỈ do bên gửi khai, KHÔNG suy ra
        # được từ ngày: chứng chỉ còn hạn vẫn có thể đã bị thu hồi.
        "key": "id_chung_chi",
        "cols": [
            ("id_chung_chi", pa.string(), _str),         # "CC-NV001-CCHN"
            ("ma_nhan_vien", pa.string(), _str),         # -> dim_nhan_vien
            ("ma_loai_chung_chi", pa.string(), _str),    # -> dim_loai_chung_chi.ma_loai
            ("ma_so_chung_chi", pa.string(), _str),
            ("ngay_cap", pa.date32(), _date),
            ("ngay_het_han", pa.date32(), _date),        # NULL = vô thời hạn
            ("co_con_hieu_luc", pa.bool_(), _bool),
        ],
    },
    "fact_kpi_van_hanh": {
        # GRAIN = 1 nhân viên × 1 THÁNG. `thang_key` là YYYYMM — cùng quy ước và
        # cùng cái bẫy với `fact_ke_hoach_doanh_thu`: `dim_date` khoá theo NGÀY nên
        # không join thẳng được.
        #
        # `kpi_muc_tieu` là CỘT, không phải hằng 100: mục tiêu khác nhau theo vị
        # trí và theo kỳ. Hardcode trong service là làm sai đúng những người có
        # mục tiêu riêng.
        "key": "id_kpi_van_hanh",
        "key_parts": ("thang_key", "ma_nhan_vien"),
        "cols": [
            ("id_kpi_van_hanh", pa.string(), _str),      # tự sinh: "<thang>_<nv>"
            ("thang_key", pa.int32(), _int),             # YYYYMM
            ("ma_nhan_vien", pa.string(), _str),         # -> dim_nhan_vien
            ("ma_phong_ban", pa.string(), _str),         # khoa LÚC CHỐT KỲ
            ("kpi_phan_tram", pa.float64(), _float),
            ("kpi_muc_tieu", pa.float64(), _float),
            ("ma_trang_thai_hoat_dong", pa.string(), _str),  # -> dim_trang_thai_lam_viec
        ],
    },
    "fact_cme_tich_luy": {
        # GRAIN = 1 nhân viên × 1 kỳ. `dinh_muc_gio` là CỘT vì spec tự mâu thuẫn
        # (60 giờ ở bảng tổng quan · 48 giờ/2 năm theo TT 22/2013 · "5 năm" ở tab
        # CME) — đọc định mức từ dòng dữ liệu thì không chỗ nào phải chọn hộ.
        # KHÔNG có cột `phan_tram_hoan_thanh`: suy ra được từ hai cột ngay cạnh.
        "key": "id_cme_tich_luy",
        "key_parts": ("thang_key", "ma_nhan_vien"),
        "cols": [
            ("id_cme_tich_luy", pa.string(), _str),      # tự sinh: "<thang>_<nv>"
            ("thang_key", pa.int32(), _int),             # YYYYMM
            ("ma_nhan_vien", pa.string(), _str),         # -> dim_nhan_vien
            ("id_chung_chi_hanh_nghe", pa.string(), _str),   # -> dim_chung_chi_hanh_nghe
            ("dinh_muc_gio", pa.int32(), _int),
            ("so_gio_tich_luy", pa.int32(), _int),
            ("so_hieu_cc_dt", pa.string(), _str),        # số hiệu chứng chỉ ĐÀO TẠO
            ("ngay_cap_cc_dt", pa.date32(), _date),
        ],
    },
    "fact_ca_truc_khoa_ngay": {
        # GRAIN = 1 khoa × 1 ca × 1 NGÀY.
        #
        # `so_thieu` là cột DẪN XUẤT (định biên − đã phân công) mà bên gửi khai
        # tường minh, cùng lập luận với `phan_loai_su_co` của M10: số này hiện
        # thẳng lên thẻ cảnh báo. KHÔNG kẹp âm ở đây — phân công thừa người là
        # chuyện có thật; tầng đọc mới lọc `so_thieu > 0`.
        "key": "id_ca_truc_khoa",
        "key_parts": ("ngay_key", "ma_phong_ban", "ma_ca_truc"),
        "cols": [
            ("id_ca_truc_khoa", pa.string(), _str),      # tự sinh: "<ngay>_<khoa>_<ca>"
            ("ngay_key", pa.int32(), _int),              # YYYYMMDD -> dim_date
            ("ma_phong_ban", pa.string(), _str),         # -> dim_phong_ban
            ("ma_ca_truc", pa.string(), _str),           # -> dim_ca_truc
            ("so_dinh_bien", pa.int32(), _int),
            ("so_da_phan_cong", pa.int32(), _int),
            ("so_thieu", pa.int32(), _int),              # có thể ÂM (thừa người)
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
            f"{_TRINO_CATALOG}.{NAMESPACE}.{ident[1]} ({e}). Chạy tay trên Trino rồi ingest lại: "
            f"ALTER TABLE {_TRINO_CATALOG}.{NAMESPACE}.{ident[1]} {ddl};"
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
        # EXPLICIT_LOCATION=0 ⇒ để Polaris tự đặt theo base location của catalog.
        # Chỉ đúng khi base = s3://hdos-warehouse/, lúc đó Polaris tự ghép namespace
        # thành .../hdos_silver/<bảng> — trùng layout cũ. Base sâu hơn thì phải ép.
        kwargs = {"schema": _target_schema(spec)}
        if EXPLICIT_LOCATION:
            kwargs["location"] = f"s3://{BUCKET}/{NAMESPACE}/{table}"
        return catalog.create_table(ident, **kwargs)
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


def _compose_key(row, parts, convs):
    """Dựng khoá ĐƠN từ PK GHÉP: (20260724, 1400) → '20260724_1400'.

    Máy upsert dưới đây chỉ biết một cột khoá (`_dedup` + `In(key, …)`), nên bảng
    nào có PK nhiều cột thì khai `key_parts` trong TABLE_SPECS và cột khoá tổng
    hợp được sinh ở đây. Chạy converter của TỪNG cột thành phần trước khi nối, để
    '1400' (chuỗi) và 1400 (số) ra cùng một khoá — không thì cùng một mốc snapshot
    gửi 2 kiểu sẽ thành 2 dòng.

    Thiếu bất kỳ thành phần nào ⇒ None ⇒ dòng đó rơi khỏi filter overwrite và chỉ
    được append, đúng như hành vi sẵn có với bảng khoá đơn thiếu khoá.
    """
    vals = [convs[p](row.get(p)) for p in parts]
    return None if any(v is None for v in vals) else "_".join(str(v) for v in vals)


def _dedup(rows, key):
    """Trong 1 lô, cùng khoá thì bản CUỐI thắng (khớp semantics 'mới nhất')."""
    seen = {}
    for r in rows:
        seen[r.get(key)] = r
    return list(seen.values())


def upsert_batch(table: str, rows: list[dict], meta: dict, retries: int = 5) -> dict:
    """Upsert 1 lô sang <catalog silver>.<namespace>.<table>. Ném exception nếu thất bại
    (bên gọi bọc try/except để KHÔNG làm hỏng request — raw đã ghi xong)."""
    from pyiceberg.exceptions import CommitFailedException
    from pyiceberg.expressions import In

    spec = TABLE_SPECS.get(table)
    if spec is None:
        return {"status": "skipped", "reason": f"chưa khai TABLE_SPECS cho '{table}'"}

    catalog = _catalog_singleton()
    key = spec["key"]
    key_conv = next(c for n, _, c in spec["cols"] if n == key)

    # PK ghép (hiện chỉ fact_pacs_storage): sinh cột khoá tổng hợp trước khi dedup.
    # Làm trên BẢN SAO — `rows` là dict gốc của request, raw zone dùng chung, không
    # được để hàm này nhét thêm cột vào dữ liệu của bên gọi.
    if parts := spec.get("key_parts"):
        convs = {n: c for n, _, c in spec["cols"]}
        rows = [{**r, key: _compose_key(r, parts, convs)} for r in rows]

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
