"""Contract /care-status — "Tổng hợp tình hình khám chữa bệnh" (spec 15–22).

Mỗi dòng = một TRẠNG THÁI trong luồng khám ngoại trú của ngày hôm nay, kèm số
bệnh nhân đang đứng ở đó (spec sub "Số lượng bệnh nhân").

`ma` là KHOÁ HỢP ĐỒNG, không phải `ten`: front-end khớp icon/màu theo `ma`, nên
đổi nhãn tiếng Việt ở đây không làm vỡ gì. Đó là bài học từ card KPI của M02 —
nơi nhãn card bị dùng làm khoá và đổi nhãn thì drill-down im lặng ngừng hoạt động.
"""

from ...common.schemas import ApiModel


class CareStatusRow(ApiModel):
    ma: str            # khoá bền: dang_ky · cho_kham · dang_kham · …
    ten: str           # nhãn hiển thị trên trục biểu đồ
    mo_ta: str         # "Ý nghĩa" của spec — front-end đưa vào tooltip
    so_luong: int = 0  # số bệnh nhân đang ở trạng thái này
    thu_tu: int = 0    # thứ tự trong luồng khám, KHÔNG theo số lượng
    nguon: str = "silver"  # silver · mock — xem common/schemas.py
