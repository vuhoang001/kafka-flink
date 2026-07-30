"""Truy vấn /revenue-daily — cùng nguồn với card "Doanh thu".

Không có câu riêng: dùng `doanh_thu_theo_ngay()` của base. Không lọc ngày thì tổng
của drawer cộng ra đúng con số trên tile, vì cả hai đọc cùng một kỳ mart.
"""

from ...common.repository import BaseExecutiveRepository


class RevenueDailyRepository(BaseExecutiveRepository):
    pass
