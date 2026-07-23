"""Truy vấn /sepsis-alerts — CHƯA CÓ NGUỒN THẬT, và sẽ còn chưa có một thời gian.

NEWS2 cần sinh hiệu theo giờ (nhịp thở, SpO2, mạch, huyết áp, nhiệt độ, ý thức).
Warehouse HIS hiện tại không có bảng nào chứa chúng — `fact_bed_stay` chỉ tới mức
đợt nằm giường. Muốn map dữ liệu thật thì phải ingest luồng sinh hiệu trước
(xem docs/HUONG-DAN-INGEST.md), rồi thêm câu query vào class này và bỏ nhánh mock
trong service. Cấu trúc slice để sẵn đúng cho lúc đó.
"""

from ...common.repository import BaseNoiTruRepository


class SepsisAlertsRepository(BaseNoiTruRepository):
    pass
