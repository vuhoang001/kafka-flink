"""Truy vấn /lab/tat.

Không có query riêng: dùng thẳng `tat_theo_nhom_xn()` của BaseClsRepository, CÙNG
câu với 2 card TAT của /lab/kpis. Biểu đồ và card mà chạy 2 câu khác nhau thì sớm
muộn cũng lệch số, và người xem sẽ tin cái nào?
"""

from ...common.repository import BaseClsRepository


class LabTatRepository(BaseClsRepository):
    pass
