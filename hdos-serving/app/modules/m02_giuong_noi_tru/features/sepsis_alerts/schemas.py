"""Contract /sepsis-alerts (drill-down card "Sepsis Alert NEWS2≥5")."""

from pydantic import Field

from ...common.schemas import ApiModel, Page


class SepsisAlertRow(ApiModel):
    mrn: str
    ten_benh_nhan: str
    khoa: str
    giuong: str | None = None
    news2: int = 0
    status: str | None = None          # info / warning / critical (theo NEWS2)
    # Thành phần điểm NEWS2 — hiển thị để điều dưỡng đối chiếu, không tính lại.
    nhip_tho: int | None = None
    spo2: int | None = None
    mach: int | None = None
    huyet_ap_tam_thu: int | None = None
    nhiet_do: float | None = None
    y_thuc: str | None = None
    lactate: float | None = None
    gio_do: str | None = None
    xu_huong: str | None = None        # up / down / flat
    chan_doan: str | None = None
    ngay_nam_vien: int | None = None
    khang_sinh_gio: int | None = None  # giờ kể từ mũi kháng sinh đầu; null = chưa dùng


class SepsisAlertsPage(Page):
    items: list[SepsisAlertRow] = Field(default_factory=list)
    # Tổng hợp theo NGƯỠNG đang lọc, không theo trang.
    tong_canh_bao: int = 0
    nguy_kich: int = 0
    min_news2: int = 0
    cap_nhat: str | None = None
    nguon: str = "mock"
