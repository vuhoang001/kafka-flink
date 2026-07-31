"""Contract /cme/progress."""

from ...common.schemas import ApiModel


class CmeProgressRow(ApiModel):
    ma_nhan_vien: str | None = None
    ten_nhan_vien: str
    vai_tro: str | None = None
    ma_phong_ban: str | None = None
    ten_phong_ban: str | None = None
    # None = kỳ này CHƯA NỘP số liệu, khác hẳn 0 giờ (xem service).
    so_gio_tich_luy: int | None = None
    dinh_muc_gio: int | None = None
    cme_hien_tai: str | None = None          # nhãn "49/48"
    phan_tram_hoan_thanh: float | None = None
    trang_thai: str | None = None            # critical | warning | success | info
    gap_analysis: str | None = None
    thang_key: int | None = None
    so_hieu_cc_dt: str | None = None
    ngay_cap_cc_dt: str | None = None
    id_chung_chi_hanh_nghe: str | None = None
    cchn_ngay_het_han: str | None = None
