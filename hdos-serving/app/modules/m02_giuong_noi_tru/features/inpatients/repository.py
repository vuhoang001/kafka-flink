"""Truy vấn /inpatients — CHƯA CÓ NGUỒN THẬT.

Danh sách BN nội trú kèm NEWS2 / ICD / pathway không dựng được từ warehouse hiện
tại: `fact_bed_stay` chỉ có patientrecordid + khoa + ngày vào/ra, không có sinh
hiệu để chấm NEWS2, cũng không có chẩn đoán ở mức đợt nằm. Class giữ chỗ để cắm
query khi luồng ingest bổ sung — service đang trả mock.
"""

from ...common.repository import BaseNoiTruRepository


class InpatientsRepository(BaseNoiTruRepository):
    pass
