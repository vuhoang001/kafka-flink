"""Contract /byt-criteria/detail."""

from pydantic import Field

from ...common.schemas import ApiModel, TieuChiRow


class CriteriaDetailPage(ApiModel):
    """Một trang bảng 83 tiêu chí.

    ⚠️ `total` (tổng dòng khớp bộ lọc, thường là 83) KHÁC `so_co_diem` (số tiêu
    chí đã vào mẫu số điểm trung bình). Khoảng lệch giữa hai số chính là những
    tiêu chí chưa chấm hoặc không áp dụng — đừng dùng lẫn nhau.
    """

    items: list[TieuChiRow] = Field(default_factory=list)
    total: int = 0
    limit: int = 20
    offset: int = 0
    ma_ky: str | None = None
    ky_label: str | None = None
    ma_phan: str | None = None        # bộ lọc phần A–E đang bật
    so_co_diem: int = 0               # mẫu số THẬT của điểm trung bình
    diem_tb: float | None = None      # điểm TB của đúng tập đang lọc
