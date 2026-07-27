"""Business logic /ai/flags — KHÔNG CÓ NGUỒN, trả rỗng.

Trước đây trả mock 3 phim (xuất huyết não, nốt phổi, tràn khí màng phổi) — đã bỏ,
cùng lý do với /ai/kpis: số bịa trông không khác gì số thật trên màn hình.

Cần cột cờ AI + độ tin cậy trên `fact_cdha` mới dựng được danh sách này.
"""


class AiFlagsService:
    def flags(self) -> list[dict]:
        return []
