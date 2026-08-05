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


class KhoaCoCanhBao(ApiModel):
    """Một mục trong dropdown lọc khoa của bảng cảnh báo."""

    ma_phong_ban: str
    ten_phong_ban: str | None = None
    so_ho_so: int = 0


class NgayCoLoi(ApiModel):
    """Một ngày đối soát CÓ LỖI — mục trong ô lọc thời gian.

    Danh sách rời rạc chứ không phải ô lịch: RPA quét cả những ngày sạch bong, cho
    một cái lịch thì người dùng bấm trúng ngày sạch và không biết hôm đó RPA chưa
    chạy hay chạy mà không thấy gì.
    """

    ngay: str                          # '2026-07-27'
    so_ho_so: int = 0


class BillingAlertPage(ApiModel):
    """Một trang cảnh báo + ngữ cảnh ngày đối soát đang xem.

    `tong_rui_ro` cộng theo CÙNG bộ lọc với `items` — lọc một khoa mà tổng vẫn là
    của toàn viện thì người dùng đi tìm những dòng không có trong bảng.

    `total` LÀ TỔNG SỐ HỒ SƠ KHỚP BỘ LỌC, không phải `len(items)`: bảng phân trang
    ở DATABASE nên `items` chỉ có một trang, và front-end lấy `total` làm mẫu số
    của thanh phân trang.
    """

    items: list[BillingAlertRow] = Field(default_factory=list)
    total: int = 0
    limit: int = 20
    offset: int = 0
    ngay: str | None = None            # ngày đối soát đang xem, '2026-07-27'
    nhan: str | None = None            # 'đối soát 27/07'
    ma_phong_ban: str | None = None    # bộ lọc khoa đang bật
    q: str | None = None               # từ khoá đang tìm (echo lại để FE đối chiếu)
    # Options của ô lọc khoa, rút từ CHÍNH ngày đối soát đang xem. Đi kèm trang dữ
    # liệu vì front-end không còn cầm cả bảng để tự rút ra danh sách khoa nữa.
    khoa: list[KhoaCoCanhBao] = Field(default_factory=list)
    # Options của ô lọc THỜI GIAN, mới nhất trước. Phần tử đầu chính là ngày mặc
    # định của card (cùng điều kiện `kq_ra_soat <> 'OK'`).
    ngay_options: list[NgayCoLoi] = Field(default_factory=list)
    tong_rui_ro: float = 0
    tong_rui_ro_nhan: str | None = None
    so_khoa: int = 0
