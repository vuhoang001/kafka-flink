"""Business logic /radiology/kpi-daily — không có mock, chưa đọc được thì trả [].

Trả nguyên PHÚT như trong mart, KHÔNG đổi sang giờ: đây là endpoint chuỗi số cho
biểu đồ, việc quy đổi đơn vị để FE quyết. (Card /radiology/kpis thì có đổi — nó
hiển thị một con số duy nhất cho người đọc.)
"""

from .repository import RadiologyKpiDailyRepository


class RadiologyKpiDailyService:
    def __init__(self, repo: RadiologyKpiDailyRepository):
        self.repo = repo

    def daily(self, limit: int) -> list[dict]:
        return self.repo.daily(limit)
