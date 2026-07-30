"""Contract /inventory/{ma_thuoc_vtyt}."""

from pydantic import Field

from ...common.schemas import ApiModel, MatHangRow


class LoRow(ApiModel):
    """Một LÔ của mặt hàng tại một kho, ở ngày chốt."""

    so_lo: str
    ma_kho: str
    ten_kho: str | None = None          # None = kho không còn trong danh mục
    sl_ton_kho: float = 0
    han_su_dung: str | None = None      # ISO 'YYYY-MM-DD'
    # Âm = ĐÃ QUÁ HẠN. Không kẹp về 0: quá hạn 12 ngày và còn hạn 12 ngày là hai
    # tình huống ngược nhau hoàn toàn (một cái phải huỷ, một cái phải xuất gấp).
    so_ngay_con_han: int | None = None


class StockDetail(ApiModel):
    """Chi tiết một mặt hàng: thuộc tính danh mục + phân rã theo lô."""

    mat_hang: MatHangRow
    lo: list[LoRow] = Field(default_factory=list)

    # Thuộc tính danh mục chỉ hiện ở drawer (bảng danh sách không đủ chỗ).
    ten_hoat_chat: str | None = None
    ham_luong: str | None = None
    ma_duong_dung: str | None = None
    duong_dung: str | None = None
    so_dang_ky: str | None = None
    ma_nhom_byt: str | None = None
    phan_loai: str | None = None

    # Nhóm đấu thầu. `co_dau_thau = false` ⇒ ba trường còn lại là None, và mặt
    # hàng đó cũng KHÔNG có phân nhóm ABC (không có giá thì không xếp hạng được
    # theo giá trị tiêu thụ — xem `seed_build._xep_abc`).
    co_dau_thau: bool | None = None
    so_qd_thau: str | None = None
    so_luong_thau: float | None = None
    don_gia_thau: float | None = None

    mo_ta_abc: str | None = None
    mo_ta_ven: str | None = None

    ngay_chot: int | None = None
    ngay_label: str | None = None
