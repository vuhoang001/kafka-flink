"""Business logic /ai/kpis — KHÔNG CÓ NGUỒN, trả rỗng.

TRƯỚC ĐÂY TRẢ MOCK (sensitivity 92.4%, Dice 0.87, 8 phim flag). Đã bỏ hẳn: những
con số đó trông y hệt số thật trên giao diện, không có cách nào để người xem biết
là bịa. Một dashboard vận hành mà lẫn số bịa với số thật thì mọi con số trên đó đều
mất giá trị.

VÌ SAO CHƯA CÓ NGUỒN:
  · Sensitivity / Dice là kết quả ĐÁNH GIÁ MÔ HÌNH, không phải dữ liệu vận hành —
    chúng không nằm trong lakehouse và cũng không nên nằm ở đó.
  · "Phim AI flag hôm nay" thì ĐẾM ĐƯỢC, nhưng cần cột cờ AI trên `fact_cdha`.
    Spec CĐHA hiện chưa có cột đó.

Muốn có số thật: bổ sung cột cờ AI + độ tin cậy vào spec `fact_cdha`, rồi đếm ở đây.
"""


class AiKpisService:
    def kpis(self) -> list[dict]:
        return []
