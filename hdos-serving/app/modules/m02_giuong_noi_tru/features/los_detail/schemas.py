"""Contract /los-detail (drill-down card "LOS trung bình")."""

from pydantic import Field

from ...common.schemas import ApiModel, Page


class LosDetailRow(ApiModel):
    departmentname: str
    so_dot_dieu_tri: int = 0
    los_trung_binh: float = 0
    # Chênh lệch (ngày) so với LOS toàn viện — dương = khoa nằm lâu hơn mặt bằng.
    chenh_lech: float | None = None
    status: str | None = None
    # Hai cột dưới CHƯA có trong mart_inpatient_los → null khi đọc gold thật, chỉ
    # có giá trị ở nhánh mock. Đừng vẽ biểu đồ phụ thuộc chúng.
    los_trung_vi: float | None = None
    so_ca_dai_ngay: int | None = None


class LosDetailPage(Page):
    items: list[LosDetailRow] = Field(default_factory=list)
    los_toan_vien: float | None = None
    tong_dot_dieu_tri: int = 0
    min_cases: int = 0
    nguon: str = "mock"
