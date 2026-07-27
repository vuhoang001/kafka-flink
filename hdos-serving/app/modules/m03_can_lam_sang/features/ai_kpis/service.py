"""Business logic /ai/kpis — CÒN LÀ MOCK (không cần repository).

Không có nguồn nào để thay: chỉ số mô hình AI (sensitivity, Dice) là kết quả đánh
giá mô hình, không nằm trong lakehouse. Chỉ card "Phim AI flag hôm nay" là đếm
được, nhưng phải có cột cờ AI trên `fact_cdha` — hiện chưa có.
"""

from ... import data


class AiKpisService:
    def kpis(self) -> list[dict]:
        return data.AI_KPIS
