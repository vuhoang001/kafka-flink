"""CDC HDOS: HIS public.tb_patient → Kafka (Debezium) → Iceberg hdos_bronze.patient_cdc.

Khác nhánh batch JDBC của hdos_bronze.py (chạy lại full mỗi lần): job này stream
liên tục, upsert theo patientid nên bronze luôn phản chiếu HIS gần thời gian thực.

LƯU Ý PII: tb_patient có 129 cột, phần lớn là PII bệnh nhân (patientname,
patient_cmtnd, cccd_data, patientphone, diachi, nguoilienhe_*, imagedata) và dữ
liệu sức khoẻ nhạy cảm (tiensubenhbanthan, diung, benhmantinh), thậm chí oliupass.
Chỉ 20 cột dưới đây được stream — allowlist, giống cách hdos_common.BRONZE_TABLES
chọn cột. Muốn thêm cột thì sửa CẢ 3 chỗ: đây, column.include.list trong
cdc/hdos-patient-connector.json, và GRANT trong cdc/hdos-cdc-setup.sql.

Kiểu thời gian: connector đặt time.precision.mode=connect → Debezium phát
timestamp dạng millis (Kafka Connect Timestamp) → Flink map sang TIMESTAMP(3).
"""

import os

from cdc_common import run_cdc


HDOS_BUCKET = os.environ.get("MINIO_BUCKET_HDOS", "hdos-warehouse")


CDC_TABLES = [
    {
        "name":     "patient",
        "topic":    "hdos.public.tb_patient",
        "pk":       "patientid",
        "group_id": "flink-hdos-patient",
        "sink":     "iceberg.hdos_bronze.patient_cdc",
        "location": f"s3://{HDOS_BUCKET}/hdos_bronze/patient_cdc",
        "columns": (
            "patientid INT, "
            "patientcode STRING, "
            "birthdayyear INT, "
            "birthdaymonth INT, "
            "birthdayday INT, "
            "dm_gioitinhid INT, "
            "dm_bloodtypeid INT, "
            "dm_blood_rh_typeid INT, "
            "dm_nghenghiepid INT, "
            "dm_dantocid INT, "
            "dm_quocgiaid INT, "
            "dm_tongiaoid INT, "
            "dm_trinhdohocvanid INT, "
            "dm_tinhcode STRING, "
            "dm_huyencode STRING, "
            "dm_xacode STRING, "
            "dm_thekhamchuabenhtypeid INT, "
            "hospitalunitid INT, "
            "createddate TIMESTAMP(3), "
            "version TIMESTAMP(3)"
        ),
    }
]


if __name__ == "__main__":
    run_cdc(CDC_TABLES, pipeline_name="hdos-patient-cdc-bronze")
