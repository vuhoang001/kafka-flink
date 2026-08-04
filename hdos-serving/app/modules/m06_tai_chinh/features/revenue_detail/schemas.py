"""Contract /revenue/detail (riêng nghiệp vụ này)."""

from pydantic import Field

from ...common.schemas import ApiModel


class PhieuThuRow(ApiModel):
    """Một DÒNG DỊCH VỤ trên phiếu thu — KHÔNG phải một phiếu.

    Nhiều dòng chung một `so_phieu` là chuyện thường (một phiếu nhiều dịch vụ), nên
    đếm số dòng KHÔNG bằng đếm số phiếu. Dải tổng hợp của drawer trả cả hai con số
    để không ai phải đoán.
    """

    id_thu_ngan: str
    so_phieu: str | None = None
    loai_phieu: str | None = None      # Thu tiền | Tạm ứng | Hoàn ứng | Miễn giảm
    la_doanh_thu: bool = False
    ngay: str | None = None            # '2026-07-27'
    gio: str | None = None             # '11:00'
    ma_benh_nhan: str | None = None
    ten_benh_nhan: str | None = None
    ma_phong_ban: str | None = None
    ten_phong_ban: str | None = None
    ma_dich_vu: str | None = None      # NULL với phiếu tạm ứng / hoàn ứng
    ten_dich_vu: str | None = None
    loai_dich_vu: str | None = None
    doi_tuong_key: int | None = None
    ten_doi_tuong: str | None = None
    luot_dieu_tri_id: int | None = None   # NULL = ngoại trú
    thanh_tien: float = 0
    bhyt_tra: float = 0                # QUỸ BHYT chi trả
    bh_tu_tra: float = 0               # BẢO HIỂM TƯ NHÂN chi trả (tách 03/08/2026)
    bn_tra: float = 0
    bncct: float = 0
    bntt: float = 0


class TongHop(ApiModel):
    so_phieu: int = 0                  # DISTINCT số phiếu, khác số dòng
    so_benh_nhan: int = 0
    tong_tien: float = 0
    tong_tien_nhan: str | None = None
    tong_bhyt: float = 0               # quỹ BHYT
    tong_bh_tu: float = 0              # bảo hiểm tư nhân
    tong_bn: float = 0


class RevenueDetailPage(ApiModel):
    items: list[PhieuThuRow] = Field(default_factory=list)
    total: int = 0                     # TỔNG DÒNG khớp bộ lọc, không phải len(items)
    limit: int = 20
    offset: int = 0
    ky: str = "ngay"
    tu: str | None = None
    den: str | None = None
    nhan: str | None = None
    chi_doanh_thu: bool = True
    doi_tuong_key: int | None = None   # bộ lọc đang bật
    ma_phong_ban: str | None = None
    loai_phieu: str | None = None
    tong_hop: TongHop = Field(default_factory=TongHop)
