"""Contract /credentials/expiring — 4 khoá bắt buộc của FE + trường bổ sung."""

from ...common.schemas import ApiModel


class ExpiringCredentialRow(ApiModel):
    # ── Hợp đồng FE (bắt buộc, không null) ──
    staff: str
    credential: str
    expiry: str                              # dd/mm/yyyy — FE hiện thẳng
    days_left: int                           # ÂM = đã quá hạn

    # ── Bổ sung ──
    id_chung_chi: str | None = None
    ma_nhan_vien: str | None = None
    vai_tro: str | None = None
    ma_phong_ban: str | None = None
    ten_phong_ban: str | None = None
    ma_loai_chung_chi: str | None = None
    ma_so_chung_chi: str | None = None
    ngay_cap: str | None = None
    ngay_het_han: str | None = None
    trang_thai: str | None = None            # Còn hạn | Sắp hết hạn | Quá hạn
    tone: str | None = None
    co_con_hieu_luc: bool | None = None
