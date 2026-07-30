"""Truy vấn /revenue-breakdown — cùng nguồn với card KPI "Doanh thu".

Cố ý KHÔNG viết câu SQL riêng: tổng của biểu đồ phải bằng con số trên card, nên
dùng chung nhóm truy vấn doanh thu của BaseExecutiveRepository (`theo_doi_tuong`,
`doanh_thu_hom_nay`). Ở đó cũng ghi rõ chuyện ba bảng doanh thu spec yêu cầu hiện
chưa tồn tại và cơ chế hai tầng silver → gold.
"""

from ...common.repository import BaseExecutiveRepository


class RevenueBreakdownRepository(BaseExecutiveRepository):
    pass
