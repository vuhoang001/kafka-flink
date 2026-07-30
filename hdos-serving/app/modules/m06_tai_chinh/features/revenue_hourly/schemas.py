"""Contract /revenue/hourly (riêng nghiệp vụ này)."""

from pydantic import Field

from ...common.schemas import ApiModel


class GioRow(ApiModel):
    """Một khung giờ trên biểu đồ doanh thu theo giờ.

    `luy_ke` là doanh thu CỘNG DỒN tới hết giờ đó — đi kèm để biểu đồ vẽ được cả
    cột (giờ cao điểm) lẫn đường (tiến độ so kế hoạch) mà front-end không phải tự
    cộng lại; hai bên tự cộng là hai bên có đường để lệch.
    """

    time_key: int
    gio: int
    nhan_gio: str                      # "9h"
    khung_gio: str | None = None       # Ca sáng / Ca chiều / …
    doanh_thu: float = 0
    so_dong: int = 0
    luy_ke: float = 0


class HourlyResponse(ApiModel):
    """Biểu đồ theo giờ + ngữ cảnh ngày đang xem.

    KHÔNG có `forecast_eod`: dự báo cuối ngày là hạng mục ML riêng, spec xếp ngoài
    phạm vi — xem docstring `service.py`.
    """

    ngay: str | None = None            # '2026-07-27'
    nhan: str | None = None            # 'ngày 27/07'
    items: list[GioRow] = Field(default_factory=list)
    tong: float = 0
    tong_nhan: str | None = None       # '14,3 triệu'
    gio_cao_diem: str | None = None    # '11h'
