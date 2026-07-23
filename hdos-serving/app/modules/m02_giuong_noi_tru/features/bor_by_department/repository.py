"""Truy vấn /bor-by-department — cùng nguồn với card KPI "BOR toàn viện".

Cố ý KHÔNG viết câu SQL riêng: drill-down phải cộng ra đúng con số trên card, nên
dùng chung `bed_occupancy()` / `census_date()` của BaseNoiTruRepository. Câu riêng
là cách nhanh nhất để tile nói 546 còn drawer cộng ra 512.
"""

from ...common.repository import BaseNoiTruRepository


class BorByDepartmentRepository(BaseNoiTruRepository):
    pass
