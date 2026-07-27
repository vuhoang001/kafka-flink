"""Contract /stats-by-department (riêng nghiệp vụ này)."""

from ...common.schemas import ApiModel


class DeptStat(ApiModel):
    """Thống kê mổ của một khoa, TOÀN KỲ dữ liệu (không phải hôm nay)."""

    ten_khoa: str
    so_ca_mo: int = 0
    phut_mo_tb: float | int = 0      # thời lượng mổ trung bình (phút)
    so_tai_bien: int = 0
    so_tu_vong: int = 0
