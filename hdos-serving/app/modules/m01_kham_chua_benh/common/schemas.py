"""Pydantic models DÙNG CHUNG giữa nhiều nghiệp vụ.

Chỉ đặt ở đây những model bị CHIA SẺ (vd KpiCard dùng cho cả kpis lẫn silver_kpis,
ExamVisitRow dùng cho các drawer). Model riêng của một nghiệp vụ đặt trong
`features/<ten>/schemas.py`.
"""

from pydantic import BaseModel, ConfigDict, Field


class ApiModel(BaseModel):
    """Base: giữ trường phụ (extra) để không cắt dữ liệu repo trả kèm."""

    model_config = ConfigDict(extra="allow")


class KpiCard(ApiModel):
    label: str
    # Endpoint thật trả số (round → int); mock có card ghép chuỗi ("3 / 8 / 14")
    # nên cho phép str để fallback không vỡ response_model.
    value: int | float | str = 0
    trend: str | None = None
    status: str | None = None
    unit: str | None = None


class VisitByDepartment(ApiModel):
    departmentname: str
    so_chi_dinh: int | None = None
    doanh_thu: float | None = None
    phan_bhyt: float | None = None
    ma_phong_ban: str | None = None
    cho_tb_phut: int | None = None
    # Chỉ nhánh SILVER trả 2 cột dưới (mart DM không có) → endpoint DM để null.
    dang_cho: int | None = None       # số lượt chưa được gọi vào khám
    cho_max_phut: int | None = None   # chờ lâu nhất trong khoa
    cap_cuu: int | None = None
    ngay: str | None = None


class FlowDaily(ApiModel):
    date_key: str
    year: int | None = None
    month: int | None = None
    so_luot_kham: int | None = None
    so_benh_nhan: int | None = None
    dang_cho: int | None = None
    dang_kham: int | None = None
    da_kham: int | None = None


class ExamVisitRow(ApiModel):
    """Một lượt khám. Các drawer khác nhau kèm thêm cột (vd so_phut_cho)."""

    so_kham_benh_id: str
    ma_benh_nhan: str | None = None
    ten_benh_nhan: str | None = None
    trang_thai_kham_id: int | None = None
    trang_thai_kham_desc: str | None = None
    ten_phong_ban: str | None = None
    time_dang_ky_kham: str | None = None
    time_bat_dau_kham: str | None = None


class ExamVisitWithWait(ExamVisitRow):
    so_phut_cho: int | None = None


class Page(ApiModel):
    """Phần envelope chung của mọi endpoint phân trang."""

    page: int
    page_size: int
    total: int
    total_pages: int


class ExamVisitsWithWaitPage(Page):
    """Dùng chung cho /emergency-visits và /waiting-patients (item có so_phut_cho)."""

    items: list[ExamVisitWithWait] = Field(default_factory=list)
    ngay: str | None = None
