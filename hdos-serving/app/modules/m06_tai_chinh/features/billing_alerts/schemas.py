"""Contract /billing-alerts — dùng `HoSoBhytRow` chia sẻ với /insurance-claims."""

from pydantic import Field

from ...common.schemas import ApiModel, HoSoBhytRow


class BillingAlertRow(HoSoBhytRow):
    """Một dòng cảnh báo sai lệch.

    Kế thừa `HoSoBhytRow` thay vì khai lại: hai bảng của tab này hiện HAI LÁT CẮT
    của cùng một bản ghi, và một model chung là thứ giữ chúng không trôi khác nhau.
    Chỉ thêm đúng một trường mà bảng cảnh báo cần riêng.
    """

    ty_le_lech: float | None = None    # rủi ro / tổng chi của CHÍNH hồ sơ đó, %


class BillingAlertPage(ApiModel):
    """Một trang cảnh báo + ngữ cảnh ngày đối soát đang xem.

    `tong_rui_ro` cộng theo CÙNG bộ lọc với `items` — lọc một khoa mà tổng vẫn là
    của toàn viện thì người dùng đi tìm những dòng không có trong bảng.
    """

    items: list[BillingAlertRow] = Field(default_factory=list)
    total: int = 0
    limit: int = 20
    offset: int = 0
    ngay: str | None = None            # ngày đối soát đang xem, '2026-07-27'
    nhan: str | None = None            # 'đối soát 27/07'
    ma_phong_ban: str | None = None    # bộ lọc khoa đang bật
    tong_rui_ro: float = 0
    tong_rui_ro_nhan: str | None = None
    so_khoa: int = 0
