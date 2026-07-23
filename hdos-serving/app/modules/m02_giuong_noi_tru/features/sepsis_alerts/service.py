"""Business logic /sepsis-alerts — lọc theo ngưỡng NEWS2, khoa, tên/mã BN.

TOÀN BỘ LÀ MOCK (xem repository). `nguon` luôn trả "mock" để FE gắn nhãn trung
thực trên drawer — đừng bỏ cờ này đi khi cắm dữ liệu thật, hãy đổi nó thành
"gold".
"""

from ... import data
from ...common.pagination import paginate
from ...common.status import NEWS2_CRITICAL, NEWS2_WARNING, news2_status
from .repository import SepsisAlertsRepository


class SepsisAlertsService:
    def __init__(self, repo: SepsisAlertsRepository):
        self.repo = repo

    def sepsis_alerts(self, page, page_size, min_news2, khoa, q) -> dict:
        nguong = NEWS2_WARNING if min_news2 is None else min_news2

        rows = [
            {**r, "status": news2_status(r["news2"])}
            for r in data.SEPSIS_ALERTS
            if r["news2"] >= nguong
        ]

        # Tổng hợp tính TRƯỚC filter khoa/tên: card KPI đếm toàn viện, drawer phải
        # nói cùng con số dù người dùng đang lọc một khoa.
        tong_canh_bao = len(rows)
        nguy_kich = sum(1 for r in rows if r["news2"] >= NEWS2_CRITICAL)
        cap_nhat = max((r["gio_do"] for r in rows if r.get("gio_do")), default=None)

        if khoa:
            needle = khoa.lower()
            rows = [r for r in rows if needle in r["khoa"].lower()]
        if q:
            needle = q.lower()
            rows = [r for r in rows
                    if needle in r["ten_benh_nhan"].lower() or needle in r["mrn"].lower()]

        # Nặng nhất lên đầu — drawer này mở ra để tìm bệnh nhân cần xử lý trước.
        rows.sort(key=lambda r: -r["news2"])

        return paginate(
            rows, page, page_size,
            tong_canh_bao=tong_canh_bao,
            nguy_kich=nguy_kich,
            min_news2=nguong,
            cap_nhat=cap_nhat,
            nguon="mock",
        )
