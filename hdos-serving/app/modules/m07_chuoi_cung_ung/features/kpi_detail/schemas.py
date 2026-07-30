"""Contract /kpis/detail."""

from pydantic import Field

from ...common.schemas import ApiModel, MatHangRow


class LoCanDateRow(ApiModel):
    """Một LÔ cận date. Hạt KHÁC `MatHangRow` — xem docstring service."""

    ma_thuoc_vtyt: str
    ten_thuoc_vtyt: str | None = None
    don_vi_tinh: str | None = None
    abc_ved: str
    so_lo: str
    ma_kho: str
    ten_kho: str | None = None
    sl_ton_kho: float = 0
    han_su_dung: str | None = None
    so_ngay_con_han: int | None = None


class KpiDetail(ApiModel):
    """Drill-down của MỘT card.

    Hai mảng, mỗi lần chỉ MỘT cái có dữ liệu — vì 3 card đầu ở hạt MÃ còn card
    cận date ở hạt LÔ. Nhồi lô vào `items` thì cột "Tồn kho" đổi nghĩa giữa các
    card mà không có gì báo; tách hai mảng thì front-end buộc phải render đúng
    bảng cho đúng hạt.
    """

    items: list[MatHangRow] = Field(default_factory=list)   # 3 card đầu (hạt MÃ)
    lo: list[LoCanDateRow] = Field(default_factory=list)    # card cận date (hạt LÔ)
    # ⚠️ HAI TỔNG KHÁC NHAU:
    #   `total`      — khớp điều kiện card + BỘ LỌC PHỤ (mẫu số phân trang)
    #   `total_card` — chỉ điều kiện card, LUÔN bằng con số trên card KPI
    total: int = 0
    total_card: int = 0
    limit: int = 20
    offset: int = 0
    loc: dict = Field(default_factory=dict)     # bộ lọc phụ đang bật
    loai: str
    loai_label: str
    don_vi: str                     # "mã" hoặc "lô" — đơn vị của `total`
    ngay_chot: int | None = None
    ngay_label: str | None = None
