r"""
HDOS Gold — Silver → Star Schema (Kimball) + marts. Lát cắt Tài chính + lõi.

    dim_service   dim_service_object   dim_department   dim_staff   dim_patient   dim_date
          \             |                  |               |            |           /
           +─────────────────  fact_service_order  (grain: 1 chỉ định dịch vụ) ────+
                              fact_service_invoice  (grain: 1 dòng hóa đơn)
                              fact_patient_visit    (grain: 1 lượt khám — header)

- fact_service_order = fact TRUNG TÂM (tb_servicedata): vừa lâm sàng vừa viện phí.
- dim_service_object = chiều VÀNG (BHYT/viện phí/dịch vụ) — mọi mart tài chính slice theo.
- BẪY grain: tongchiphi có ở cả patient_visit (header) lẫn tổng service_order (line).
  Mart doanh thu dùng service_order (line). Đừng cộng với patient_visit.

MỞ RỘNG: thêm domain (lab/mổ/dược) = thêm bảng vào Bronze/Silver rồi thêm dim/fact/mart
ở đây. Xem docs/hdos/pipeline.md §Mở rộng.

Full-rebuild: CREATE OR REPLACE TABLE AS SELECT. Thứ tự: dim → fact → mart.

Chạy:  make hdos-gold
"""

from spark_session import get_spark
from hdos_common import ensure_namespace, NS_GOLD


# ══ DIMENSIONS ═══════════════════════════════════════════════════════════════
DIMS = {
    "dim_service": """
        SELECT serviceid, ma_bhyt, ten_dich_vu, nhom_dich_vu_id,
               don_gia, gia_thanh_toan
        FROM iceberg.hdos_silver.dm_service
    """,

    "dim_service_object": """
        SELECT dm_serviceobjectid, ten_doi_tuong, vat
        FROM iceberg.hdos_silver.dm_serviceobject
    """,

    "dim_department": """
        SELECT departmentid, departmentcode, departmentname,
               dm_khoilamsangid AS khoi_lam_sang_id, so_giuong
        FROM iceberg.hdos_silver.department
    """,

    "dim_staff": """
        SELECT nhanvienid AS userid, nhanviencode, ho_ten, chuc_vu,
               dm_nhanvientypeid AS loai_nhan_vien_id, khoachucnangid AS khoa_id,
               isdanglamviec
        FROM iceberg.hdos_silver.nhanvien
    """,

    # 1 dòng/người thật (patientid). Nhiều lượt khám/người → dedup giữ lượt mới nhất.
    "dim_patient": """
        WITH ranked AS (
            SELECT patientid, dm_patientrecordtypeid, patientrecorddate,
                   row_number() OVER (
                       PARTITION BY patientid ORDER BY patientrecorddate DESC
                   ) AS rn
            FROM iceberg.hdos_silver.patientrecord
            WHERE patientid IS NOT NULL
        )
        SELECT patientid,
               dm_patientrecordtypeid AS loai_ho_so_id,
               patientrecorddate      AS lan_kham_gan_nhat
        FROM ranked WHERE rn = 1
    """,

    # Chiều thời gian — 1 dòng/ngày trong dải ngày chỉ định dịch vụ.
    "dim_date": """
        WITH bounds AS (
            SELECT min(date(servicedatadate)) AS d0,
                   max(date(servicedatadate)) AS d1
            FROM iceberg.hdos_silver.servicedata
            WHERE servicedatadate IS NOT NULL
        ),
        days AS (
            SELECT explode(sequence(d0, d1, interval 1 day)) AS date_key FROM bounds
        )
        SELECT date_key,
               year(date_key)               AS year,
               quarter(date_key)            AS quarter,
               month(date_key)              AS month,
               day(date_key)                AS day,
               weekofyear(date_key)         AS week_of_year,
               date_format(date_key,'EEEE') AS weekday_name,
               dayofweek(date_key) IN (1,7) AS is_weekend
        FROM days
    """,
}


# ══ FACTS ════════════════════════════════════════════════════════════════════
FACTS = {
    # Fact trung tâm — 1 chỉ định dịch vụ. Kéo date_key sẵn để join dim_date.
    "fact_service_order": """
        SELECT servicedataid,
               serviceid,                              -- FK dim_service
               dm_serviceobjectid,                     -- FK dim_service_object
               departmentid,                           -- FK dim_department
               userid,                                 -- FK dim_staff
               patientrecordid, medicalrecordid,
               date(servicedatadate) AS date_key,      -- FK dim_date
               dm_servicedatastatusid,
               servicedatadate, do_servicedatadate,
               datediff(do_servicedatadate, servicedatadate) AS ngay_cho_thuc_hien,
               soluong, dongia, miengiam,
               tongchiphi, tongbhyt, tongbenhnhan, tongnguonkhac, tongdathu
        FROM iceberg.hdos_silver.servicedata
    """,

    # Grain hóa đơn — 1 dòng dịch vụ trên hóa đơn.
    "fact_service_invoice": """
        SELECT serviceinvoiceid,
               serviceid, dm_serviceobjectid, departmentid, userid,
               patientrecordid, invoiceid, servicedataid,
               date(invoicedate) AS date_key,
               soluong, dongia, miengiam, sotiendathu,
               sotiendathu_vat0, sotiendathu_vat5, sotiendathu_bhyt,
               sotiencanthu, tongchiphi, tongbhyt, tongdathu,
               huyphieu_status
        FROM iceberg.hdos_silver.serviceinvoice
    """,

    # Header lượt khám — 1 lượt. tongchiphi = tổng line (đừng cộng với fact line).
    "fact_patient_visit": """
        SELECT patientrecordid,
               patientid,                              -- FK dim_patient
               dm_patientrecordtypeid,
               date(patientrecorddate) AS date_key,    -- FK dim_date
               tongchiphi, tongchiphi_vp, tongchiphi_bh,
               tongbhyt, tongbenhnhan, tongnguonkhac,
               tuyen_benh_vien, chi_tra_trai_tuyen
        FROM iceberg.hdos_silver.patientrecord
    """,
}


# ══ MARTS (nuôi endpoint HDOS — xem docs/hdos/dimensional-model.md) ═══════════
MARTS = {
    # Dashboard /revenue + M06 — doanh thu/ngày, tách BHYT vs bệnh nhân tự trả.
    "mart_revenue_daily": """
        SELECT d.date_key, d.year, d.month,
               count(*)                 AS so_chi_dinh,
               round(sum(f.tongchiphi))   AS doanh_thu,
               round(sum(f.tongbhyt))     AS phan_bhyt,
               round(sum(f.tongbenhnhan)) AS phan_benh_nhan
        FROM iceberg.hdos_gold.fact_service_order f
        JOIN iceberg.hdos_gold.dim_date d ON f.date_key = d.date_key
        GROUP BY d.date_key, d.year, d.month
        ORDER BY d.date_key
    """,

    # M06 /revenue/breakdown — doanh thu theo khoa.
    "mart_revenue_by_department": """
        SELECT dep.departmentname,
               count(*)                 AS so_chi_dinh,
               round(sum(f.tongchiphi))   AS doanh_thu,
               round(sum(f.tongbhyt))     AS phan_bhyt
        FROM iceberg.hdos_gold.fact_service_order f
        JOIN iceberg.hdos_gold.dim_department dep ON f.departmentid = dep.departmentid
        GROUP BY dep.departmentname
        ORDER BY doanh_thu DESC
    """,

    # M06 /insurance-claims — cơ cấu theo đối tượng (chiều vàng).
    "mart_revenue_by_service_object": """
        SELECT so.ten_doi_tuong,
               count(*)                 AS so_chi_dinh,
               round(sum(f.tongchiphi))   AS doanh_thu,
               round(sum(f.tongbhyt))     AS phan_bhyt,
               round(sum(f.tongbenhnhan)) AS phan_benh_nhan
        FROM iceberg.hdos_gold.fact_service_order f
        JOIN iceberg.hdos_gold.dim_service_object so ON f.dm_serviceobjectid = so.dm_serviceobjectid
        GROUP BY so.ten_doi_tuong
        ORDER BY doanh_thu DESC
    """,
}


def build(spark, table, sql):
    full = f"{NS_GOLD}.{table}"
    spark.sql(f"CREATE OR REPLACE TABLE {full} USING iceberg AS {sql}")
    print(f"[gold] {full}: {spark.table(full).count()} dòng")


def main():
    spark = get_spark("hdos_gold")
    ensure_namespace(spark, NS_GOLD)              # namespace HDOS ở bucket riêng

    print("── DIMENSIONS ──")
    for t, sql in DIMS.items():
        build(spark, t, sql)

    print("── FACTS ──")
    for t, sql in FACTS.items():
        build(spark, t, sql)

    print("── MARTS ──")
    for t, sql in MARTS.items():
        build(spark, t, sql)

    spark.stop()
    print("HDOS Gold (star schema) xong.")


if __name__ == "__main__":
    main()
