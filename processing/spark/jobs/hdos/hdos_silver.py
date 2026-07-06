"""
HDOS Silver — bronze.hdos_* → silver.hdos_*: làm sạch, cast kiểu, đổi tên.

Trọng tâm Silver ở đây:
  - Tiền (float trong HIS) → decimal(18,2). Fix đuôi lẻ 218191768.38...
  - Đổi tên cột danh mục dài dòng → tên gọn dùng chung.
  - Giữ khóa tự nhiên để Gold join.

Full-rebuild: CREATE OR REPLACE TABLE ... AS SELECT (atomic). Khi chuyển CDC,
Silver có thể nâng lên MERGE + watermark như Olist (olist_comon) — chưa cần lúc này.

Chạy:  make hdos-silver
"""

from spark_session import get_spark
from hdos_common import ensure_namespace, NS_SILVER


SILVER = {
    # ── Danh mục ──
    "dm_serviceobject": """
        SELECT dm_serviceobjectid,
               dm_serviceobjectname AS ten_doi_tuong,   -- BHYT/viện phí/dịch vụ...
               vat
        FROM iceberg.hdos_bronze.dm_serviceobject
    """,
    "dm_billaccount_group": """
        SELECT dm_billaccount_groupid,
               dm_billaccount_groupcode,
               dm_billaccount_groupname AS ten_nhom_tk
        FROM iceberg.hdos_bronze.dm_billaccount_group
    """,
    "department": """
        SELECT departmentid, departmentcode, departmentname,
               dm_departmenttypeid, dm_khoilamsangid,
               CAST(sogiuongthucke AS int) AS so_giuong,
               userid_truongkhoa
        FROM iceberg.hdos_bronze.department
    """,
    "dm_service": """
        SELECT dm_05_danhmucdichvuid       AS serviceid,
               ma_dich_vu                   AS ma_bhyt,
               ten_dich_vu,
               dm_05_danhmucdichvugroupid   AS nhom_dich_vu_id,
               CAST(don_gia AS decimal(18,2))        AS don_gia,
               CAST(gia_thanh_toan AS decimal(18,2)) AS gia_thanh_toan,
               ma_cskcb
        FROM iceberg.hdos_bronze.dm_service
    """,
    # nhanvien đã strip PII ở Bronze — Silver chỉ đổi tên.
    "nhanvien": """
        SELECT nhanvienid, nhanviencode,
               nhanvienname    AS ho_ten,
               nhanvienchucvu  AS chuc_vu,
               dm_nhanvientypeid, khoachucnangid, dm_gioitinhid, isdanglamviec
        FROM iceberg.hdos_bronze.nhanvien
    """,

    # ── Header lượt khám ──
    "patientrecord": """
        SELECT patientrecordid, patientid, dm_patientrecordtypeid,
               CAST(patientrecorddate AS timestamp) AS patientrecorddate,
               noichuyendenid,
               CAST(tongchiphi     AS decimal(18,2)) AS tongchiphi,
               CAST(tongchiphi_vp  AS decimal(18,2)) AS tongchiphi_vp,
               CAST(tongchiphi_bh  AS decimal(18,2)) AS tongchiphi_bh,
               CAST(tongbhyt       AS decimal(18,2)) AS tongbhyt,
               CAST(tongbenhnhan   AS decimal(18,2)) AS tongbenhnhan,
               CAST(tongnguonkhac  AS decimal(18,2)) AS tongnguonkhac,
               tuyen_benh_vien, chi_tra_trai_tuyen
        FROM iceberg.hdos_bronze.patientrecord
    """,

    # ── Fact trung tâm: chỉ định dịch vụ + viện phí ──
    "servicedata": """
        SELECT servicedataid, serviceid, patientrecordid, medicalrecordid, treatmentid,
               dm_serviceobjectid, dm_servicedatastatusid, departmentid, roomid, userid,
               dm_billaccount_groupid, dm_servicegroupid, servicegroupid,
               equipmentid, instrumentid,
               CAST(servicedatadate    AS timestamp) AS servicedatadate,
               CAST(servicedatausedate AS timestamp) AS servicedatausedate,
               CAST(do_servicedatadate AS timestamp) AS do_servicedatadate,
               CAST(validated_date     AS timestamp) AS validated_date,
               CAST(end_date           AS timestamp) AS end_date,
               CAST(soluong       AS decimal(18,2)) AS soluong,
               CAST(dongia        AS decimal(18,2)) AS dongia,
               CAST(miengiam      AS decimal(18,2)) AS miengiam,
               CAST(tongchiphi    AS decimal(18,2)) AS tongchiphi,
               CAST(tongbhyt      AS decimal(18,2)) AS tongbhyt,
               CAST(tongbenhnhan  AS decimal(18,2)) AS tongbenhnhan,
               CAST(tongnguonkhac AS decimal(18,2)) AS tongnguonkhac,
               CAST(tongdathu     AS decimal(18,2)) AS tongdathu,
               servicecode, servicename
        FROM iceberg.hdos_bronze.servicedata
    """,

    # ── Fact hóa đơn dịch vụ ──
    "serviceinvoice": """
        SELECT serviceinvoiceid, patientrecordid, servicedataid, serviceid, invoiceid,
               medicalrecordid, userid, departmentid, roomid,
               dm_billaccount_groupid, dm_serviceobjectid,
               CAST(invoicedate AS timestamp) AS invoicedate,
               CAST(soluong          AS decimal(18,2)) AS soluong,
               CAST(dongia           AS decimal(18,2)) AS dongia,
               CAST(miengiam         AS decimal(18,2)) AS miengiam,
               CAST(sotiendathu      AS decimal(18,2)) AS sotiendathu,
               CAST(sotiendathu_vat0 AS decimal(18,2)) AS sotiendathu_vat0,
               CAST(sotiendathu_vat5 AS decimal(18,2)) AS sotiendathu_vat5,
               CAST(sotiendathu_bhyt AS decimal(18,2)) AS sotiendathu_bhyt,
               CAST(sotiencanthu     AS decimal(18,2)) AS sotiencanthu,
               CAST(tongchiphi       AS decimal(18,2)) AS tongchiphi,
               CAST(tongbhyt         AS decimal(18,2)) AS tongbhyt,
               CAST(tongdathu        AS decimal(18,2)) AS tongdathu,
               huyphieu_status, isngoaigio
        FROM iceberg.hdos_bronze.serviceinvoice
    """,
}


def build(spark, short, sql):
    table = f"{NS_SILVER}.{short}"
    spark.sql(f"CREATE OR REPLACE TABLE {table} USING iceberg AS {sql}")
    print(f"[silver] {table}: {spark.table(table).count()} dòng")


def main():
    spark = get_spark("hdos_silver")
    ensure_namespace(spark, NS_SILVER)            # namespace HDOS ở bucket riêng

    for short, sql in SILVER.items():
        build(spark, short, sql)

    spark.stop()
    print("HDOS Silver xong.")


if __name__ == "__main__":
    main()
