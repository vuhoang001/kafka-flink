"""Truy vấn /bed-occupancy — cùng nguồn với card KPI "BOR toàn viện".

Cố ý KHÔNG viết câu SQL riêng: biểu đồ phải cộng ra đúng con số trên card, nên
dùng chung `bed_occupancy()` của BaseExecutiveRepository. Câu riêng là cách nhanh
nhất để tile nói 78% còn biểu đồ cộng ra 74%.
"""

from ...common.repository import BaseExecutiveRepository


class BedOccupancyRepository(BaseExecutiveRepository):
    pass
