"""Contract /revenue-daily — drill-down của tile "Doanh thu" (spec 3–4)."""

from pydantic import Field

from ...common.schemas import ApiModel, Page


class RevenueDayRow(ApiModel):
    ngay: str                          # YYYY-MM-DD
    doanh_thu: float = 0
    # None (không phải 0) khi nguồn không có số này — xem `doanh_thu_theo_ngay`.
    # `phan_bhyt` là QUỸ BHYT chi trả, KHÔNG gồm bảo hiểm tư nhân (tách 03/08/2026).
    phan_bhyt: float | None = None
    # Bảo hiểm TƯ NHÂN chi trả. Chỉ đường silver có; rơi về mart partner thì None.
    phan_bh_tu_nhan: float | None = None
    phan_benh_nhan: float | None = None
    so_chi_dinh: int | None = None


class RevenueDailyPage(Page):
    items: list[RevenueDayRow] = Field(default_factory=list)
    # ── Tổng hợp của KHOẢNG ĐANG XEM (sau filter ngày, trước phân trang) ────
    # Khác các drawer kia: ở đây filter ngày ĐỔI kỳ báo cáo, nên tổng phải đi theo
    # khoảng người dùng chọn — cộng cả kỳ trong khi bảng chỉ hiện một tháng là vô
    # nghĩa. Không lọc ngày ⇒ đúng bằng con số trên tile (cộng dồn cả kỳ mart).
    tong_doanh_thu: float = 0
    so_ngay: int = 0
    tu_ngay: str | None = None
    den_ngay: str | None = None
    trung_binh_ngay: float = 0
    nguon: str = "mock"
