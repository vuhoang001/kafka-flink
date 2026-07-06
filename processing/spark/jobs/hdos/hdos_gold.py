r"""
HDOS Gold — Silver → Star Schema (Kimball) + marts.
Phủ M01/M02/M03/M04/M06/M07/M09 (khám, nội trú, CLS, mổ, tài chính, dược, nhân sự).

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

Full-rebuild: DROP PURGE + CREATE TABLE ... LOCATION (bucket HDOS) AS SELECT. Thứ tự: dim → fact → mart.

Chạy:  make hdos-gold
"""

from spark_session import get_spark
from hdos_common import ensure_namespace, create_table, table_location, NS_GOLD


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

    # Chiều thời gian — dải ngày phủ TẤT CẢ fact (không chỉ servicedata: bệnh án
    # nội trú có ngày vượt max của servicedata → inner join dim_date sẽ rớt dòng).
    "dim_date": """
        WITH all_dates AS (
            SELECT date(servicedatadate) AS d FROM iceberg.hdos_silver.servicedata
            UNION ALL SELECT date(patientrecorddate)    FROM iceberg.hdos_silver.patientrecord
            UNION ALL SELECT date(invoicedate)          FROM iceberg.hdos_silver.serviceinvoice
            UNION ALL SELECT date(medicalrecorddate_in) FROM iceberg.hdos_silver.medicalrecord
            UNION ALL SELECT date(ngayvao)              FROM iceberg.hdos_silver.servicedata_bed
            UNION ALL SELECT date(ngaythuchien)         FROM iceberg.hdos_silver.servicedata_cdha
            UNION ALL SELECT date(ngaypttt)             FROM iceberg.hdos_silver.servicedata_pttt
            UNION ALL SELECT date(medicinebilldate)     FROM iceberg.hdos_silver.medicinebill
            UNION ALL SELECT date(begintime)            FROM iceberg.hdos_silver.nhanvienactivity
        ),
        bounds AS (
            SELECT min(d) AS d0, max(d) AS d1
            FROM all_dates
            WHERE d >= date'2000-01-01'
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

    "dim_medicine": """
        SELECT medicineid, ma_thuoc, ten_thuoc, hoat_chat, don_vi_tinh,
               don_gia, don_gia_bhyt, nhom_thuoc_id
        FROM iceberg.hdos_silver.dm_medicine
    """,

    "dim_diagnosis": """
        SELECT icd10, ten_benh, chuong, nhom, ma_drg, is_ung_thu
        FROM iceberg.hdos_silver.dm_icd10
    """,

    # ── M08 ──
    "dim_equipment": """
        SELECT equipmentid, nhom_thiet_bi_id, ten_thiet_bi, ky_hieu, ma_may,
               so_luu_hanh, congty_sx, nuoc_sx, nam_sx, nam_su_dung, hd_tu, hd_den
        FROM iceberg.hdos_silver.dm_equipment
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
               CASE WHEN do_servicedatadate >= servicedatadate
                    THEN datediff(do_servicedatadate, servicedatadate)
               END AS ngay_cho_thuc_hien,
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

    # ── M02 Nội trú ── (670 bệnh án có out < in trong HIS → LOS chỉ tính khi out >= in)
    "fact_medical_record": """
        SELECT medicalrecordid, patientrecordid, departmentid, roomid, bedid, userid_dieutri,
               date(medicalrecorddate_in) AS date_key,
               medicalrecorddate_in, medicalrecorddate_out,
               CASE WHEN medicalrecorddate_out >= medicalrecorddate_in
                    THEN datediff(medicalrecorddate_out, medicalrecorddate_in)
               END AS so_ngay_nam,
               chandoan_icd10, dm_ketquadieutriid,
               isphauthuat, istaibien, isbienchung
        FROM iceberg.hdos_silver.medicalrecord
    """,
    "fact_bed_stay": """
        SELECT servicedata_bedid, patientrecordid, medicalrecordid, departmentid, roomid, bedid,
               date(ngayvao) AS date_key, ngayvao, ngayra,
               CASE WHEN ngayra >= ngayvao THEN datediff(ngayra, ngayvao) END AS so_ngay_giuong
        FROM iceberg.hdos_silver.servicedata_bed
        WHERE coalesce(huy_is, 0) = 0
    """,

    # ── M03 Cận lâm sàng ──
    # BẪY dữ liệu thật: lab không có timestamp dùng được (createdate NULL 100%,
    # testdate rác 99.9%) → ngày lấy từ CHỈ ĐỊNH (servicedata, khớp ~73%);
    # TAT chỉ tính được ở số ít dòng có testdate sạch.
    "fact_lab_result": """
        SELECT l.instrumentresultdataid, l.instrumentid, l.servicedataid,
               l.testcode, l.testname, l.testvalue, l.testunit, l.testrange,
               date(s.servicedatadate) AS date_key,
               s.servicedatadate AS order_date, l.testdate,
               CASE WHEN l.testdate >= s.servicedatadate
                    THEN (unix_timestamp(l.testdate) - unix_timestamp(s.servicedatadate)) / 60.0
               END AS tat_phut
        FROM iceberg.hdos_silver.lab_result l
        LEFT JOIN iceberg.hdos_silver.servicedata s ON l.servicedataid = s.servicedataid
    """,
    # BẪY: ngaynhap = ngày NHẬP LIỆU (sau thực hiện ở 100% ca) → TAT đúng
    # = ngaytraketqua - ngaythuchien (không âm ở toàn bộ dữ liệu thật).
    "fact_imaging_order": """
        SELECT servicedata_cdhaid, patientrecordid, medicalrecordid, servicedataid, equipmentid,
               date(ngaythuchien) AS date_key, ngaynhap, ngaythuchien, ngaytraketqua,
               CASE WHEN ngaytraketqua >= ngaythuchien
                    THEN (unix_timestamp(ngaytraketqua) - unix_timestamp(ngaythuchien)) / 60.0
               END AS phut_tra_kq
        FROM iceberg.hdos_silver.servicedata_cdha
    """,

    # ── M04 Phẫu thuật ──
    "fact_surgery": """
        SELECT servicedata_ptttid, patientrecordid, medicalrecordid, serviceid,
               departmentid, roomid, userid_phauthuatvien_1, userid_bacsigayme,
               date(ngaypttt) AS date_key, ngaypttt, ngaypttt_end,
               (unix_timestamp(ngaypttt_end) - unix_timestamp(ngaypttt)) / 60.0 AS phut_mo,
               dm_pttt_loaiid, dm_pttt_taibienid, dm_pttt_tuvongid,
               chandoan_sau_phauthuat_icd10
        FROM iceberg.hdos_silver.servicedata_pttt
    """,

    # ── M07 Dược ──
    "fact_medicine_bill": """
        SELECT medicinebillid, patientrecordid, userid_bacsi, departmentid, roomid,
               medicalrecordid, chandoan_icd10,
               date(medicinebilldate) AS date_key, medicinebilldate,
               tongchiphi, tongdathu, tongmiengiam, tongtienhoadon
        FROM iceberg.hdos_silver.medicinebill
    """,
    # 37% dòng không có ngày xuất (đã NULL ở Silver) → fallback ngày phiếu thuốc.
    "fact_medicine_dispense": """
        SELECT d.medicinedataid, d.medicineid, d.medicinebillid, d.servicedataid, d.medicinestoreid,
               coalesce(date(d.medicine_export_date), date(b.medicinebilldate)) AS date_key,
               d.soluong, d.medicine_gia, d.medicine_gia_ban, d.giabhyt, d.giavienphi, d.giadichvu
        FROM iceberg.hdos_silver.medicinedata d
        LEFT JOIN iceberg.hdos_silver.medicinebill b ON d.medicinebillid = b.medicinebillid
    """,
    # Periodic snapshot — cần cột ngày chụp (nguồn không có → ngày build).
    "fact_inventory_snapshot": """
        SELECT medicinestoreid, medicineid, departmentid, roomid,
               soluongdauky, soluongtonkho, soluongduyetxuat, soluongluutru,
               current_date() AS snapshot_date
        FROM iceberg.hdos_silver.medicinestore
    """,

    # ── M09 Nhân sự ──
    "fact_staff_activity": """
        SELECT nhanvienactivityid, nhanvienid, servicedataid, treatmentid, activitytypeid,
               date(begintime) AS date_key, begintime, endtime,
               (unix_timestamp(endtime) - unix_timestamp(begintime)) / 60.0 AS phut_lam
        FROM iceberg.hdos_silver.nhanvienactivity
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

    # M06 thêm — tổng hợp BHYT theo đối tượng từ hóa đơn (grain line).
    # Loại phiếu huỷ (huyphieu_status=1, ~954 phiếu trong dữ liệu thật).
    "mart_insurance_summary": """
        SELECT so.ten_doi_tuong,
               count(*)                   AS so_dong,
               round(sum(fi.tongchiphi))  AS tong_chi_phi,
               round(sum(fi.tongbhyt))    AS tong_bhyt,
               round(sum(fi.sotiendathu)) AS da_thu
        FROM iceberg.hdos_gold.fact_service_invoice fi
        JOIN iceberg.hdos_gold.dim_service_object so ON fi.dm_serviceobjectid = so.dm_serviceobjectid
        WHERE coalesce(fi.huyphieu_status, 0) = 0
        GROUP BY so.ten_doi_tuong
        ORDER BY tong_chi_phi DESC
    """,

    # M01 — lượt khám + số bệnh nhân duy nhất theo ngày.
    "mart_patient_flow_daily": """
        SELECT d.date_key, d.year, d.month,
               count(*)                    AS so_luot_kham,
               count(DISTINCT f.patientid) AS so_benh_nhan
        FROM iceberg.hdos_gold.fact_patient_visit f
        JOIN iceberg.hdos_gold.dim_date d ON f.date_key = d.date_key
        GROUP BY d.date_key, d.year, d.month
        ORDER BY d.date_key
    """,

    # M02 — số ngày nằm viện trung bình (LOS) theo khoa.
    "mart_inpatient_los": """
        SELECT dep.departmentname,
               count(*)                    AS so_dot_dieu_tri,
               round(avg(f.so_ngay_nam),1) AS los_trung_binh
        FROM iceberg.hdos_gold.fact_medical_record f
        JOIN iceberg.hdos_gold.dim_department dep ON f.departmentid = dep.departmentid
        WHERE f.so_ngay_nam BETWEEN 0 AND 365
        GROUP BY dep.departmentname
        ORDER BY so_dot_dieu_tri DESC
    """,

    # M03 — KPI xét nghiệm theo ngày (số XN + TAT trung bình phút).
    "mart_lab_kpi": """
        SELECT d.date_key,
               count(*)                 AS so_xet_nghiem,
               round(avg(f.tat_phut),1) AS tat_phut_tb
        FROM iceberg.hdos_gold.fact_lab_result f
        JOIN iceberg.hdos_gold.dim_date d ON f.date_key = d.date_key
        GROUP BY d.date_key
        ORDER BY d.date_key DESC
    """,

    # M03 — KPI chẩn đoán hình ảnh theo ngày.
    "mart_radiology_kpi": """
        SELECT d.date_key,
               count(*)                    AS so_ca_cdha,
               round(avg(f.phut_tra_kq),1) AS phut_tra_kq_tb
        FROM iceberg.hdos_gold.fact_imaging_order f
        JOIN iceberg.hdos_gold.dim_date d ON f.date_key = d.date_key
        GROUP BY d.date_key
        ORDER BY d.date_key DESC
    """,

    # M04 — thống kê phẫu thuật theo khoa (số ca, thời lượng, tai biến).
    # taibienid: 0 = không, 99 = không xác định → chỉ đếm 1..98 là tai biến thật.
    "mart_surgery_stats": """
        SELECT dep.departmentname,
               count(*)                AS so_ca_mo,
               round(avg(f.phut_mo),1) AS phut_mo_tb,
               sum(CASE WHEN f.dm_pttt_taibienid BETWEEN 1 AND 98 THEN 1 ELSE 0 END) AS so_tai_bien,
               sum(CASE WHEN f.dm_pttt_tuvongid > 0 THEN 1 ELSE 0 END)               AS so_tu_vong
        FROM iceberg.hdos_gold.fact_surgery f
        JOIN iceberg.hdos_gold.dim_department dep ON f.departmentid = dep.departmentid
        GROUP BY dep.departmentname
        ORDER BY so_ca_mo DESC
    """,

    # M07 — doanh thu thuốc theo ngày.
    "mart_pharmacy_revenue": """
        SELECT d.date_key, d.year, d.month,
               count(*)                 AS so_phieu,
               round(sum(f.tongchiphi)) AS doanh_thu_thuoc
        FROM iceberg.hdos_gold.fact_medicine_bill f
        JOIN iceberg.hdos_gold.dim_date d ON f.date_key = d.date_key
        GROUP BY d.date_key, d.year, d.month
        ORDER BY d.date_key DESC
    """,

    # M07 — tiêu thụ thuốc (top theo tiền).
    "mart_drug_consumption": """
        SELECT m.ten_thuoc, m.hoat_chat,
               round(sum(f.soluong))                    AS tong_so_luong,
               round(sum(f.soluong * f.medicine_gia_ban)) AS tong_tien
        FROM iceberg.hdos_gold.fact_medicine_dispense f
        JOIN iceberg.hdos_gold.dim_medicine m ON f.medicineid = m.medicineid
        GROUP BY m.ten_thuoc, m.hoat_chat
        ORDER BY tong_tien DESC
        LIMIT 50
    """,

    # M07 — tồn kho thuốc.
    "mart_inventory_status": """
        SELECT m.ten_thuoc, m.don_vi_tinh,
               round(sum(f.soluongtonkho)) AS ton_kho
        FROM iceberg.hdos_gold.fact_inventory_snapshot f
        JOIN iceberg.hdos_gold.dim_medicine m ON f.medicineid = m.medicineid
        GROUP BY m.ten_thuoc, m.don_vi_tinh
        ORDER BY ton_kho DESC
        LIMIT 100
    """,

    # M12 — hành trình bệnh nhân: 1 dòng/lượt khám kèm đếm sự kiện từ các fact.
    "mart_patient_journey": """
        SELECT v.patientrecordid, v.patientid, v.date_key,
               v.tongchiphi,
               coalesce(o.so_chi_dinh, 0)  AS so_chi_dinh,
               coalesce(mr.n, 0) > 0       AS co_noi_tru,
               coalesce(pt.n, 0) > 0       AS co_phau_thuat,
               coalesce(mb.n, 0)           AS so_don_thuoc
        FROM iceberg.hdos_gold.fact_patient_visit v
        LEFT JOIN (SELECT patientrecordid, count(*) AS so_chi_dinh
                   FROM iceberg.hdos_gold.fact_service_order GROUP BY patientrecordid) o
               ON v.patientrecordid = o.patientrecordid
        LEFT JOIN (SELECT patientrecordid, count(*) AS n
                   FROM iceberg.hdos_gold.fact_medical_record GROUP BY patientrecordid) mr
               ON v.patientrecordid = mr.patientrecordid
        LEFT JOIN (SELECT patientrecordid, count(*) AS n
                   FROM iceberg.hdos_gold.fact_surgery GROUP BY patientrecordid) pt
               ON v.patientrecordid = pt.patientrecordid
        LEFT JOIN (SELECT patientrecordid, count(*) AS n
                   FROM iceberg.hdos_gold.fact_medicine_bill GROUP BY patientrecordid) mb
               ON v.patientrecordid = mb.patientrecordid
    """,

    # M09 — khối lượng công việc theo nhân viên.
    "mart_staff_workload": """
        SELECT s.ho_ten, s.chuc_vu,
               count(*)              AS so_hoat_dong,
               round(sum(f.phut_lam)) AS tong_phut
        FROM iceberg.hdos_gold.fact_staff_activity f
        JOIN iceberg.hdos_gold.dim_staff s ON f.nhanvienid = s.userid
        GROUP BY s.ho_ten, s.chuc_vu
        ORDER BY so_hoat_dong DESC
        LIMIT 50
    """,
}


def build(spark, table, sql):
    full = f"{NS_GOLD}.{table}"
    create_table(spark, full, sql, table_location(NS_GOLD, table))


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
