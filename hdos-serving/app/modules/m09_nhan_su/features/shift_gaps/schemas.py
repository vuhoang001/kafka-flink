"""Contract /shift-gaps."""

from ...common.schemas import ApiModel


class ShiftGapRow(ApiModel):
    ma_phong_ban: str | None = None
    ten_phong_ban: str | None = None
    ma_ca_truc: str | None = None
    ten_ca: str | None = None
    so_dinh_bien: int | None = None
    so_da_phan_cong: int | None = None
    so_thieu: int | None = None
    ngay_key: int | None = None              # YYYYMMDD — ngày có lịch mới nhất
    tone: str | None = None                  # warning | critical
