"""Contract /hai/detail."""

from pydantic import Field

from ...common.schemas import ApiModel, ChiTieuKsnkRow


class HaiDetailPage(ApiModel):
    """Một trang bảng giám sát nhiễm khuẩn theo khoa.

    `tu_so`/`mau_so` ở cấp envelope là TỔNG của đúng bộ lọc đang bật (không phải
    của toàn viện), để giao diện ghi được "9 ca / 5.530 ngày-nguy cơ" ngay trên
    đầu bảng mà không mâu thuẫn với các dòng bên dưới.
    """

    items: list[ChiTieuKsnkRow] = Field(default_factory=list)
    total: int = 0
    limit: int = 20
    offset: int = 0
    ma_ky: str | None = None
    ky_label: str | None = None
    ma_phong_ban: str | None = None      # bộ lọc khoa đang bật
    ma_chi_tieu: str | None = None       # bộ lọc chỉ tiêu đang bật
    tu_so: int = 0                       # tổng tử số của tập đang lọc
    mau_so: int = 0                      # tổng mẫu số của tập đang lọc
    diem_toi_da: int | None = None
