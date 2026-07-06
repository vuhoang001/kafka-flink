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
    """Tạo namespace HDOS (idempotent)."""
    spark.sql(f"CREATE NAMESPACE IF NOT EXISTS {ns}")


def table_location(ns, short):
    """Đường dẫn bucket riêng cho 1 bảng: s3://<HDOS_BUCKET>/<layer>/<table>.

    LƯU Ý: catalog (tabulario/iceberg-rest) BỎ QUA location của namespace khi đặt
    bảng — nó luôn dùng CATALOG_WAREHOUSE gốc. Nên phải đặt LOCATION cho TỪNG bảng
    (dùng hàm này ở create_table) mới ép được data sang bucket HDOS.
    """
    sub = ns.split(".")[-1]                       # hdos_bronze / hdos_silver / hdos_gold
    return f"s3://{HDOS_BUCKET}/{sub}/{short}"


def create_table(spark, table, select_sql, location):
    """DROP (PURGE dọn data cũ nếu nằm nhầm bucket) rồi CREATE tại LOCATION chỉ định."""
    spark.sql(f"DROP TABLE IF EXISTS {table} PURGE")
    spark.sql(f"CREATE TABLE {table} USING iceberg LOCATION '{location}' AS {select_sql}")
    print(f"[gold/silver/bronze] {table} @ {location}: {spark.table(table).count()} dòng")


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

    # ── Danh mục bổ sung (dim) ──
    {
        "src": "tb_dm_03_danhmucthuoc", "short": "dm_medicine", "pk": None, "big": False,
        "columns": ["dm_03_danhmucthuocid", "ma_thuoc", "ten_thuoc", "ten_hoat_chat",
                    "don_vi_tinh", "ham_luong", "duong_dung", "don_gia", "don_gia_bh",
                    "nha_sx", "nuoc_sx", "dm_03_danhmucthuocgroupid"],
    },
    {
        "src": "tb_dm_icd10", "short": "dm_icd10", "pk": None, "big": False,
        "columns": ["dm_icd10code", "dm_icd10name", "dm_icd10name_en", "dm_icd10chapter",
                    "dm_icd10group", "ma_drg", "dm_icd10_benhungthu"],
    },

    # ── M08 Thiết bị y tế ──
    {
        "src": "tb_dm_06_danhmucmayte", "short": "dm_equipment", "pk": None, "big": False,
        "columns": ["dm_06_danhmucmayyteid", "dm_06_danhmucmayytegroupid", "ten_tb",
                    "ky_hieu", "ma_may", "so_luu_hanh", "congty_sx", "nuoc_sx",
                    "nam_sx", "nam_sd", "hd_tu", "hd_den"],
    },

    # ── M02 Nội trú: bệnh án + giường ──
    {
        "src": "tb_medicalrecord", "short": "medicalrecord", "pk": "medicalrecordid", "big": False,
        "columns": ["medicalrecordid", "patientrecordid", "departmentid_in", "departmentid",
                    "roomid", "bedid", "userid_dieutri", "medicalrecorddate_in",
                    "medicalrecorddate_out", "chandoan_in_icd10", "chandoan_icd10",
                    "dm_ketquadieutriid", "dm_hinhthucravienid", "dm_medicalrecordtypeid",
                    "isphauthuat", "isthuthuat", "istaibien", "isbienchung"],
    },
    {
        "src": "tb_servicedata_bed", "short": "servicedata_bed", "pk": "servicedata_bedid", "big": False,
        "columns": ["servicedata_bedid", "patientrecordid", "medicalrecordid", "departmentid",
                    "roomid", "bedid", "userid_dieutri", "ngayvao", "ngayra",
                    "soluongnamghep", "huy_is"],
    },

    # ── M03 Cận lâm sàng: xét nghiệm + CĐHA ──
    {
        "src": "tb_instrumentresultdata", "short": "lab_result", "pk": "instrumentresultdataid", "big": True,
        "columns": ["instrumentresultdataid", "instrumentid", "instrumentresultid",
                    "servicedataid", "testcode", "testname", "testvalue", "testunit",
                    "testrange", "createdate", "testdate"],
    },
    {
        "src": "tb_servicedata_cdha", "short": "servicedata_cdha", "pk": "servicedata_cdhaid", "big": False,
        "columns": ["servicedata_cdhaid", "patientrecordid", "medicalrecordid", "servicedataid",
                    "equipmentid", "ngaynhap", "ngaythuchien", "ngaytraketqua",
                    "userid_nguoithuchien", "userid_nguoitraketqua"],
    },

    # ── M04 Phẫu thuật ──
    {
        "src": "tb_servicedata_pttt", "short": "servicedata_pttt", "pk": "servicedata_ptttid", "big": False,
        "columns": ["servicedata_ptttid", "patientrecordid", "medicalrecordid", "serviceid",
                    "departmentid", "roomid", "userid_phauthuatvien_1", "userid_bacsigayme",
                    "ngaypttt", "ngaypttt_end", "dm_pttt_loaiid", "dm_pttt_phuongphapid",
                    "dm_pttt_taibienid", "dm_pttt_tuvongid",
                    "chandoan_truoc_phauthuat_icd10", "chandoan_sau_phauthuat_icd10"],
    },

    # ── M07 Dược: hóa đơn thuốc + cấp phát + tồn kho ──
    {
        "src": "tb_medicinebill", "short": "medicinebill", "pk": "medicinebillid", "big": True,
        "columns": ["medicinebillid", "patientrecordid", "userid_bacsi", "departmentid",
                    "roomid", "medicine_nhacungcapid", "chandoan_icd10", "medicalrecordid",
                    "medicinebilldate", "medicinebillusedate", "dm_medicinebilltypeid",
                    "tongchiphi", "tongdathu", "tongmiengiam", "tongtienhoadon"],
    },
    {
        # KHÔNG có departmentid/roomid (chỉ medicine_export_room) → join khoa qua medicinebill.
        "src": "tb_medicinedata", "short": "medicinedata", "pk": "medicinedataid", "big": True,
        "columns": ["medicinedataid", "medicineid", "medicinebillid", "servicedataid",
                    "medicinestoreid", "medicine_export_room", "medicine_export_date",
                    "soluong", "medicine_gia", "medicine_gia_ban", "giabhyt", "giavienphi",
                    "giadichvu", "thuoc_duongdung", "thuoc_luongdung"],
    },
    {
        "src": "tb_medicinestore", "short": "medicinestore", "pk": "medicinestoreid", "big": False,
        "columns": ["medicinestoreid", "medicineid", "departmentid", "roomid",
                    "soluongdauky", "soluongtonkho", "soluongduyetxuat", "soluongluutru"],
    },

    # ── M09 Nhân sự: hoạt động ──
    {
        "src": "tb_nhanvienactivity", "short": "nhanvienactivity", "pk": "nhanvienactivityid", "big": True,
        "columns": ["nhanvienactivityid", "nhanvienid", "servicedataid", "treatmentid",
                    "activitytypeid", "begintime", "endtime"],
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


