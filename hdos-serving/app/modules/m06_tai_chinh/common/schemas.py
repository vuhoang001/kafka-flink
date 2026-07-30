"""Pydantic models DÙNG CHUNG giữa nhiều nghiệp vụ m06.

Chỉ đặt ở đây những model bị CHIA SẺ. Model riêng của một nghiệp vụ đặt trong
`features/<ten>/schemas.py`.

`HoSoBhytRow` nằm đây vì bảng "Hồ sơ BHYT đang xử lý" và bảng "Cảnh báo sai lệch"
hiện hai LÁT CẮT của cùng một bản ghi — một model chung để hai chỗ không bao giờ
trôi khác nhau (bài học `MatHangRow` bên M07, `TieuChiRow` bên M10).
"""

from pydantic import BaseModel, ConfigDict, Field


class ApiModel(BaseModel):
    """Base: giữ trường phụ (extra) để không cắt dữ liệu repo trả kèm."""

    model_config = ConfigDict(extra="allow")


class KpiCard(ApiModel):
    label: str
    value: int | float | str = 0
    trend: str | None = None
    status: str | None = None
    unit: str | None = None


class HoSoBhytRow(ApiModel):
    """Một hồ sơ BHYT — dùng cho cả danh sách đang xử lý lẫn cảnh báo sai lệch.

    `so_tien_rui_ro` để None khi hồ sơ SẠCH (`kq_ra_soat = 'OK'`), không phải 0:
    0 đồng rủi ro là một khẳng định, None là "không áp dụng". Trả 0 thì bảng cảnh
    báo cộng ra đúng nhưng cột lại đọc như "đã thẩm định và kết luận không mất gì".

    `ngay_cho` = số ngày hồ sơ đã nằm chờ, tính từ lúc GỬI. Với hồ sơ chưa gửi thì
    None — chưa gửi thì chưa có gì để chờ.
    """

    ma_ho_so: str
    ma_benh_nhan: str | None = None
    ten_benh_nhan: str | None = None
    ma_phong_ban: str | None = None
    ten_phong_ban: str | None = None
    ma_benh_chinh: str | None = None
    ten_benh_chinh: str | None = None
    tong_chi: float | None = None
    bhxh_de_nghi_tt: float | None = None
    bn_tu_tra: float | None = None
    kq_ra_soat: str | None = None            # OK | Cần sửa (RPA nội bộ)
    so_tien_rui_ro: float | None = None      # chỉ có khi kq_ra_soat <> OK
    loi_rpa: str | None = None
    de_xuat: str | None = None
    lan_nop_dau: bool | None = None
    trang_thai: str | None = None            # mã: CHAP_NHAN | TU_CHOI | …
    trang_thai_label: str | None = None      # mô tả tiếng Việt từ dim
    time_doi_soat: str | None = None
    time_gui_ho_so: str | None = None
    time_bhxh_tra_ket_qua: str | None = None
    ngay_cho: int | None = None


class Page(ApiModel):
    """Envelope phân trang dùng chung cho các drawer drill-down.

    ⚠️ `total` là TỔNG SỐ BẢN GHI KHỚP BỘ LỌC, KHÔNG phải số dòng của trang hiện
    tại (`len(items)`). Lấy nhầm thì trang 1 báo "20 hồ sơ" trong khi bộ lọc khớp 56.
    """

    items: list = Field(default_factory=list)
    total: int = 0
    limit: int = 20
    offset: int = 0
