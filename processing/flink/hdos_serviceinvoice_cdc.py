"""CDC HDOS: HIS public.tb_serviceinvoice → Kafka (Debezium) → Iceberg
hdos_bronze.serviceinvoice_cdc.

Giống hệt hdos_patient_cdc.py, chỉ đổi bảng + PK. Xem docs/hdos/cdc-how-it-works.md.

VÌ SAO CHỌN BẢNG NÀY (đo thật 2026-07-13, KHÔNG phải phỏng đoán):
  - 32 cột (không phải 64 như bản thiết kế ghi — số đó bị đếm gấp đôi).
    Ít cột ⇒ REPLICA IDENTITY FULL rẻ, kể cả khi bảng bị UPDATE nhiều.
  - 427.416 dòng · PK serviceinvoiceid UNIQUE · invoicedate NOT NULL 100%.
  - Nuôi 4 bảng gold: fact_service_invoice, mart_revenue_daily,
    mart_revenue_by_department, mart_revenue_by_service_object.

⚠️ LUẬN ĐIỂM "insert-mostly" KHÔNG KIỂM CHỨNG ĐƯỢC. Cột `version` NULL 100%
(427.416/427.416) nên không có mốc sửa đổi nào để đối chiếu. Đó là phỏng đoán
nghiệp vụ hợp lý, đừng trình bày như số liệu đã đo. May là không quan trọng: 32 cột
thì FULL rẻ dù bảng có bị update nhiều hay không.

KIỂU DỮ LIỆU: mọi cột tiền là `double precision`, KHÔNG có `numeric` → tránh được
bẫy decimal.handling.mode của Debezium+Avro. Đừng đổi bảng khác mà quên kiểm tra
lại chuyện này.

ALLOWLIST: dùng lại ĐÚNG 25 cột mà nhánh batch đang lấy
(hdos_common.BRONZE_TABLES → tb_serviceinvoice) ⇒ bronze-CDC và bronze-batch cùng
schema. Sửa cột thì phải sửa CẢ 3 chỗ: đây, column.include.list trong
cdc/hdos-serviceinvoice-connector.json, và allowlist bên hdos_common.py.
"""

import os

from cdc_common import run_cdc


HDOS_BUCKET = os.environ.get("MINIO_BUCKET_HDOS", "hdos-warehouse")


CDC_TABLES = [
    {
        "name":     "serviceinvoice",
        "topic":    "hdos.public.tb_serviceinvoice",
        "pk":       "serviceinvoiceid",
        "group_id": "flink-hdos-serviceinvoice",
        "sink":     "iceberg.hdos_bronze.serviceinvoice_cdc",
        "location": f"s3://{HDOS_BUCKET}/hdos_bronze/serviceinvoice_cdc",
        "columns": (
            "serviceinvoiceid INT, "
            "patientrecordid INT, "
            "invoicedate TIMESTAMP(3), "
            "servicedataid INT, "
            "serviceid INT, "
            "invoiceid INT, "
            "soluong DOUBLE, "
            "dongia DOUBLE, "
            "miengiam DOUBLE, "
            "sotiendathu DOUBLE, "
            "sotiendathu_vat0 DOUBLE, "
            "sotiendathu_vat5 DOUBLE, "
            "sotiendathu_bhyt DOUBLE, "
            "sotiencanthu DOUBLE, "
            "dm_billaccount_groupid INT, "
            "huyphieu_status INT, "
            "medicalrecordid INT, "
            "userid INT, "
            "departmentid INT, "
            "roomid INT, "
            "isngoaigio INT, "
            "dm_serviceobjectid INT, "
            "tongchiphi DOUBLE, "
            "tongbhyt DOUBLE, "
            "tongdathu DOUBLE"
        ),
    }
]


if __name__ == "__main__":
    run_cdc(CDC_TABLES, pipeline_name="hdos-serviceinvoice-cdc-bronze")
