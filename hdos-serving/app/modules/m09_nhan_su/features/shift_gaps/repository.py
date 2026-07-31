"""Truy vấn /shift-gaps — drill-down của thẻ "Thiếu ca trực".

Kế thừa toàn bộ từ base: bảng này đọc ĐÚNG câu `thieu_ca_truc()` mà thẻ KPI đọc,
nên tổng số dòng của bảng luôn bằng con số trên thẻ. Viết câu riêng ở đây là mở
đường cho thẻ nói 7 còn bảng liệt kê 9 — đúng bẫy `KpisRepository` ghi lại.
"""

from ...common.repository import BaseNhanSuRepository


class ShiftGapsRepository(BaseNhanSuRepository):
    pass
