"""
HDOS Silver — bronze.hdos_* → silver.hdos_*: làm sạch, cast kiểu, đổi tên.

Trọng tâm Silver ở đây:
  - Tiền (float trong HIS) → decimal(18,2). Fix đuôi lẻ 218191768.38...
  - Đổi tên cột danh mục dài dòng → tên gọn dùng chung.
  - Giữ khóa tự nhiên để Gold join.
  - Ngày rác 0001-01-01 (HIS dùng thay NULL) → NULL thật, Gold khỏi phải né.

Full-rebuild: DROP PURGE + CREATE TABLE ... LOCATION (bucket HDOS) AS SELECT. Khi chuyển CDC,
Silver có thể nâng lên MERGE + watermark như Olist (olist_comon) — chưa cần lúc này.

Chạy:  make hdos-silver
"""

from spark_session import get_spark
from hdos_common import ensure_namespace, create_table, table_location, NS_SILVER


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

    # ── Danh mục bổ sung ──
    "dm_medicine": """
        SELECT dm_03_danhmucthuocid AS medicineid,
               ma_thuoc, ten_thuoc, ten_hoat_chat AS hoat_chat,
               don_vi_tinh, ham_luong, duong_dung,
               CAST(don_gia AS decimal(18,2))    AS don_gia,
               CAST(don_gia_bh AS decimal(18,2)) AS don_gia_bhyt,
               nha_sx, nuoc_sx,
               dm_03_danhmucthuocgroupid AS nhom_thuoc_id
        FROM iceberg.hdos_bronze.dm_medicine
    """,
    # ── M08 Thiết bị ── (nam_sx/nam_sd/hd_* là TEXT trong HIS — giữ nguyên, không cast)
    "dm_equipment": """
        SELECT dm_06_danhmucmayyteid      AS equipmentid,
               dm_06_danhmucmayytegroupid AS nhom_thiet_bi_id,
               ten_tb                     AS ten_thiet_bi,
               ky_hieu, ma_may, so_luu_hanh,
               congty_sx, nuoc_sx, nam_sx,
               nam_sd                     AS nam_su_dung,
               hd_tu, hd_den
        FROM iceberg.hdos_bronze.dm_equipment
    """,
    "dm_icd10": """
        SELECT dm_icd10code AS icd10, dm_icd10name AS ten_benh, dm_icd10name_en,
               dm_icd10chapter AS chuong, dm_icd10group AS nhom, ma_drg,
               dm_icd10_benhungthu AS is_ung_thu
        FROM iceberg.hdos_bronze.dm_icd10
    """,

    # ── M02 Nội trú ── (ngày 0001-01-01 → NULL: 34 dòng in, 703 dòng out)
    "medicalrecord": """
        SELECT medicalrecordid, patientrecordid, departmentid_in, departmentid,
               roomid, bedid, userid_dieutri,
               CASE WHEN medicalrecorddate_in  >= timestamp'2000-01-01'
                    THEN CAST(medicalrecorddate_in  AS timestamp) END AS medicalrecorddate_in,
               CASE WHEN medicalrecorddate_out >= timestamp'2000-01-01'
                    THEN CAST(medicalrecorddate_out AS timestamp) END AS medicalrecorddate_out,
               chandoan_in_icd10, chandoan_icd10,
               dm_ketquadieutriid, dm_hinhthucravienid, dm_medicalrecordtypeid,
               isphauthuat, isthuthuat, istaibien, isbienchung
        FROM iceberg.hdos_bronze.medicalrecord
    """,
    "servicedata_bed": """
        SELECT servicedata_bedid, patientrecordid, medicalrecordid, departmentid,
               roomid, bedid, userid_dieutri,
               CASE WHEN ngayvao >= timestamp'2000-01-01'
                    THEN CAST(ngayvao AS timestamp) END AS ngayvao,
               CASE WHEN ngayra  >= timestamp'2000-01-01'
                    THEN CAST(ngayra  AS timestamp) END AS ngayra,
               soluongnamghep, huy_is
        FROM iceberg.hdos_bronze.servicedata_bed
    """,

    # ── M03 Cận lâm sàng ──
    # BẪY dữ liệu thật: createdate là TEXT và NULL 100% → bỏ hẳn;
    # testdate rác 0001-01-01 ở 99.9% dòng → NULL. Ngày của lab lấy qua servicedata ở Gold.
    "lab_result": """
        SELECT instrumentresultdataid, instrumentid, instrumentresultid, servicedataid,
               testcode, testname, testvalue, testunit, testrange,
               CASE WHEN testdate >= timestamp'2000-01-01'
                    THEN CAST(testdate AS timestamp) END AS testdate
        FROM iceberg.hdos_bronze.lab_result
    """,
    # 6 dòng ngaythuchien = 0001-01-01 → NULL (mỗi dòng lệch TAT ~2000 năm).
    "servicedata_cdha": """
        SELECT servicedata_cdhaid, patientrecordid, medicalrecordid, servicedataid, equipmentid,
               CAST(ngaynhap AS timestamp) AS ngaynhap,
               CASE WHEN ngaythuchien >= timestamp'2000-01-01'
                    THEN CAST(ngaythuchien AS timestamp) END AS ngaythuchien,
               CAST(ngaytraketqua AS timestamp) AS ngaytraketqua,
               userid_nguoithuchien, userid_nguoitraketqua
        FROM iceberg.hdos_bronze.servicedata_cdha
    """,

    # ── M04 Phẫu thuật ──
    "servicedata_pttt": """
        SELECT servicedata_ptttid, patientrecordid, medicalrecordid, serviceid,
               departmentid, roomid, userid_phauthuatvien_1, userid_bacsigayme,
               CAST(ngaypttt     AS timestamp) AS ngaypttt,
               CAST(ngaypttt_end AS timestamp) AS ngaypttt_end,
               dm_pttt_loaiid, dm_pttt_phuongphapid, dm_pttt_taibienid, dm_pttt_tuvongid,
               chandoan_truoc_phauthuat_icd10, chandoan_sau_phauthuat_icd10
        FROM iceberg.hdos_bronze.servicedata_pttt
    """,

    # ── M07 Dược ──
    "medicinebill": """
        SELECT medicinebillid, patientrecordid, userid_bacsi, departmentid, roomid,
               medicine_nhacungcapid, chandoan_icd10, medicalrecordid, dm_medicinebilltypeid,
               CAST(medicinebilldate    AS timestamp) AS medicinebilldate,
               CAST(medicinebillusedate AS timestamp) AS medicinebillusedate,
               CAST(tongchiphi     AS decimal(18,2)) AS tongchiphi,
               CAST(tongdathu      AS decimal(18,2)) AS tongdathu,
               CAST(tongmiengiam   AS decimal(18,2)) AS tongmiengiam,
               CAST(tongtienhoadon AS decimal(18,2)) AS tongtienhoadon
        FROM iceberg.hdos_bronze.medicinebill
    """,
    # medicine_export_date = 0001-01-01 ở ~37% dòng → NULL (Gold fallback sang ngày phiếu).
    "medicinedata": """
        SELECT medicinedataid, medicineid, medicinebillid, servicedataid, medicinestoreid,
               medicine_export_room,
               CASE WHEN medicine_export_date >= timestamp'2000-01-01'
                    THEN CAST(medicine_export_date AS timestamp) END AS medicine_export_date,
               CAST(soluong          AS decimal(18,2)) AS soluong,
               CAST(medicine_gia     AS decimal(18,2)) AS medicine_gia,
               CAST(medicine_gia_ban AS decimal(18,2)) AS medicine_gia_ban,
               CAST(giabhyt          AS decimal(18,2)) AS giabhyt,
               CAST(giavienphi       AS decimal(18,2)) AS giavienphi,
               CAST(giadichvu        AS decimal(18,2)) AS giadichvu,
               thuoc_duongdung, thuoc_luongdung
        FROM iceberg.hdos_bronze.medicinedata
    """,
    "medicinestore": """
        SELECT medicinestoreid, medicineid, departmentid, roomid,
               CAST(soluongdauky    AS decimal(18,2)) AS soluongdauky,
               CAST(soluongtonkho   AS decimal(18,2)) AS soluongtonkho,
               CAST(soluongduyetxuat AS decimal(18,2)) AS soluongduyetxuat,
               CAST(soluongluutru   AS decimal(18,2)) AS soluongluutru
        FROM iceberg.hdos_bronze.medicinestore
    """,

    # ── M09 Nhân sự ──
    "nhanvienactivity": """
        SELECT nhanvienactivityid, nhanvienid, servicedataid, treatmentid, activitytypeid,
               CAST(begintime AS timestamp) AS begintime,
               CAST(endtime   AS timestamp) AS endtime
        FROM iceberg.hdos_bronze.nhanvienactivity
    """,
}


def build(spark, short, sql):
    table = f"{NS_SILVER}.{short}"
    create_table(spark, table, sql, table_location(NS_SILVER, short))


def main():
    spark = get_spark("hdos_silver")
    ensure_namespace(spark, NS_SILVER)            # namespace HDOS ở bucket riêng

    for short, sql in SILVER.items():
        build(spark, short, sql)

    spark.stop()
    print("HDOS Silver xong.")


if __name__ == "__main__":
    main()
