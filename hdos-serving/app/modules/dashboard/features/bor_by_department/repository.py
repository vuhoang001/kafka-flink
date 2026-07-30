"""Truy vấn /bor-by-department — cùng nguồn với card BOR và biểu đồ giường.

Cố ý KHÔNG có câu SQL riêng: ba chỗ cùng nói về công suất giường (card KPI "BOR toàn
viện", biểu đồ "Công suất giường theo khoa", drawer này) đều đi qua
`bed_occupancy()` của base. Ba câu riêng là ba cơ hội để chúng trôi khác nhau —
đúng chuyện đã xảy ra khi dashboard đếm đợt điều trị mà M02 đếm giường.
"""

from ...common.repository import BaseExecutiveRepository


class BorByDepartmentRepository(BaseExecutiveRepository):
    pass
