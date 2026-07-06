"""
Helper dùng chung cho pipeline HDOS (nguồn HIS Postgres → medallion).

Khác Olist (đọc CSV), HDOS đọc thẳng từ HIS Postgres qua **JDBC SELECT** (batch).
Về sau các bảng lớn sẽ chuyển sang **CDC** (Debezium→Kafka→Flink) — lúc đó chỉ cần
đổi nguồn của Bronze, Silver/Gold giữ nguyên.

Config nằm ở BRONZE_TABLES (mục "cần lấy bảng nào, cột nào"). Muốn thêm domain
(lab/mổ/dược) → thêm entry vào đây + transform Silver/Gold tương ứng.

Đọc creds từ env: HIS_JDBC_URL / HIS_USER / HIS_PASSWORD (xem .env.example).
"""

import os

from pyspark.sql import functions as F

HIS_JDBC_URL = os.environ["HIS_JDBC_URL"]
HIS_USER     = os.environ["HIS_USER"]
HIS_PASSWORD = os.environ["HIS_PASSWORD"]
JDBC_DRIVER  = "org.postgresql.Driver"

# HDOS ghi vào BUCKET RIÊNG (tách khỏi Olist). Cơ chế: namespace HDOS có LOCATION
# trỏ vào bucket này → mọi bảng tạo trong namespace tự nằm ở đó, không đụng
# namespace bronze/silver/gold của Olist (vẫn ở MINIO_BUCKET).
HDOS_BUCKET = os.environ.get("MINIO_BUCKET_HDOS", "hdos-warehouse")

NS_BRONZE = "iceberg.hdos_bronze"
NS_SILVER = "iceberg.hdos_silver"
NS_GOLD   = "iceberg.hdos_gold"


def ensure_namespace(spark, ns):
    """Tạo namespace HDOS với LOCATION ở bucket riêng (idempotent).

    ns = 'iceberg.hdos_bronze' → LOCATION 's3://<HDOS_BUCKET>/hdos_bronze'.
    Bảng tạo sau trong ns sẽ mặc định nằm dưới location này.
    """
    sub = ns.split(".")[-1]                       # hdos_bronze / hdos_silver / hdos_gold
    loc = f"s3://{HDOS_BUCKET}/{sub}"
    spark.sql(f"CREATE NAMESPACE IF NOT EXISTS {ns} LOCATION '{loc}'")


# ── Cấu hình bảng nguồn cho Bronze ───────────────────────────────────────────
# columns: chỉ lấy cột cần (tránh kéo 200 cột rác + PII). big/pk: đọc chia
# partition theo pk numeric để không OOM/1-luồng với bảng hàng triệu dòng.
#
# LƯU Ý PII: tb_nhanvien có password/cmnd/bank → CHỈ lấy cột an toàn dưới đây.
BRONZE_TABLES = [
    # ── Danh mục (dimension nguồn) — nhỏ, đọc 1 luồng ──
    {
        "src": "tb_dm_serviceobject", "short": "dm_serviceobject", "pk": None, "big": False,
        "columns": ["dm_serviceobjectid", "dm_serviceobjectname", "vat"],
    },
    {
        "src": "tb_dm_billaccount_group", "short": "dm_billaccount_group", "pk": None, "big": False,
        "columns": ["dm_billaccount_groupid", "dm_billaccount_groupcode", "dm_billaccount_groupname"],
    },
    {
        "src": "tb_department", "short": "department", "pk": None, "big": False,
        "columns": ["departmentid", "departmentcode", "departmentname",
                    "dm_departmenttypeid", "dm_khoilamsangid", "sogiuongthucke",
                    "userid_truongkhoa"],
    },
    {
        "src": "tb_dm_05_danhmucdichvu", "short": "dm_service", "pk": None, "big": False,
        "columns": ["dm_05_danhmucdichvuid", "ma_dich_vu", "ten_dich_vu",
                    "dm_05_danhmucdichvugroupid", "don_gia", "gia_thanh_toan", "ma_cskcb"],
    },
    {
        # PII strip: KHÔNG lấy password/cmnd/bank/token/imagedata.
        "src": "tb_nhanvien", "short": "nhanvien", "pk": None, "big": False,
        "columns": ["nhanvienid", "nhanviencode", "nhanvienname", "nhanvienchucvu",
                    "dm_nhanvientypeid", "khoachucnangid", "dm_gioitinhid", "isdanglamviec"],
    },

    # ── Header lượt khám (dim_patient + fact_patient_visit) ──
    {
        "src": "tb_patientrecord", "short": "patientrecord", "pk": "patientrecordid", "big": True,
        "columns": ["patientrecordid", "patientid", "dm_patientrecordtypeid",
                    "patientrecorddate", "noichuyendenid",
                    "tongchiphi", "tongchiphi_vp", "tongchiphi_bh", "tongbhyt",
                    "tongbenhnhan", "tongnguonkhac", "tuyen_benh_vien", "chi_tra_trai_tuyen"],
    },

    # ── FACT trung tâm: tb_servicedata (2.7M) — chỉ định + viện phí ──
    {
        "src": "tb_servicedata", "short": "servicedata", "pk": "servicedataid", "big": True,
        "columns": ["servicedataid", "serviceid", "patientrecordid", "medicalrecordid",
                    "treatmentid", "dm_serviceobjectid", "dm_servicedatastatusid",
                    "departmentid", "roomid", "userid", "dm_billaccount_groupid",
                    "dm_servicegroupid", "servicegroupid", "equipmentid", "instrumentid",
                    "servicedatadate", "servicedatausedate", "do_servicedatadate",
                    "validated_date", "end_date",
                    "soluong", "dongia", "miengiam", "tongchiphi", "tongbhyt",
                    "tongbenhnhan", "tongnguonkhac", "tongdathu",
                    "giabhyt", "giavienphi", "giadichvu", "servicecode", "servicename"],
    },

    # ── FACT hóa đơn: tb_serviceinvoice (427k) ──
    {
        "src": "tb_serviceinvoice", "short": "serviceinvoice", "pk": "serviceinvoiceid", "big": True,
        "columns": ["serviceinvoiceid", "patientrecordid", "invoicedate", "servicedataid",
                    "serviceid", "invoiceid", "soluong", "dongia", "miengiam",
                    "sotiendathu", "sotiendathu_vat0", "sotiendathu_vat5", "sotiendathu_bhyt",
                    "sotiencanthu", "dm_billaccount_groupid", "huyphieu_status",
                    "medicalrecordid", "userid", "departmentid", "roomid", "isngoaigio",
                    "dm_serviceobjectid", "tongchiphi", "tongbhyt", "tongdathu"],
    },
]


def _dbtable(cfg):
    """Sinh subquery '(SELECT cols FROM public.tbl) t' cho JDBC dbtable."""
    cols = ", ".join(cfg["columns"]) if cfg.get("columns") else "*"
    return f"(SELECT {cols} FROM public.{cfg['src']}) AS t"


def _bounds(spark, cfg):
    """min/max của pk để chia partition khi đọc bảng lớn."""
    q = f"(SELECT min({cfg['pk']}) lo, max({cfg['pk']}) hi FROM public.{cfg['src']}) b"
    row = (
        spark.read.format("jdbc")
        .option("url", HIS_JDBC_URL).option("dbtable", q)
        .option("user", HIS_USER).option("password", HIS_PASSWORD)
        .option("driver", JDBC_DRIVER).load()
        .collect()[0]
    )
    return row["lo"], row["hi"]


def read_pg(spark, cfg, num_partitions=8):
    """Đọc 1 bảng HIS qua JDBC. Bảng big → đọc song song theo pk numeric."""
    reader = (
        spark.read.format("jdbc")
        .option("url", HIS_JDBC_URL)
        .option("dbtable", _dbtable(cfg))
        .option("user", HIS_USER)
        .option("password", HIS_PASSWORD)
        .option("driver", JDBC_DRIVER)
        .option("fetchsize", "10000")
    )
    if cfg.get("big") and cfg.get("pk"):
        lo, hi = _bounds(spark, cfg)
        if lo is not None and hi is not None and hi > lo:
            reader = (
                reader
                .option("partitionColumn", cfg["pk"])
                .option("lowerBound", int(lo))
                .option("upperBound", int(hi))
                .option("numPartitions", num_partitions)
            )
    return reader.load()


# ── Silver helpers ───────────────────────────────────────────────────────────

def cast_money(df, cols):
    """float → decimal(18,2). Fix đuôi lẻ float của HIS (218191768.38...)."""
    for c in cols:
        if c in df.columns:
            df = df.withColumn(c, F.col(c).cast("decimal(18,2)"))
    return df


def dedup_pk(df, keys):
    """Giữ 1 dòng/khoá (đề phòng bản ghi trùng khi đọc lại). Không cần order."""
    return df.dropDuplicates(keys)


def write_silver(df, short):
    table = f"{NS_SILVER}.{short}"
    df.writeTo(table).using("iceberg").createOrReplace()
    print(f"[silver] {table}: {df.count()} dòng")
