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
        "key": "ca_phau_thuat_id",       # GRAIN = 1 ca phẫu thuật
        "cols": [
            ("ca_phau_thuat_id", pa.string(), _str),   # vd PT20260727-001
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
