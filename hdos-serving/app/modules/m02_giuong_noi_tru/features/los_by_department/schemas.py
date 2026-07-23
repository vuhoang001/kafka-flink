"""Contract /los-by-department — dùng LosRow chia sẻ với /los-detail."""

from ...common.schemas import ApiModel


class LosRow(ApiModel):
    departmentname: str
    so_dot_dieu_tri: int = 0
    los_trung_binh: float = 0
