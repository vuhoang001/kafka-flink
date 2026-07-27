"""Contract /radiology/kpi-daily (riêng nghiệp vụ này)."""

from ...common.schemas import ApiModel


class RadiologyKpiDaily(ApiModel):
    # Nhận cả str lẫn int — cùng lý do đã ghi ở LabKpiDaily.date_key.
    date_key: str | int
    so_ca_cdha: int | None = None
    # PHÚT, không phải giờ. FE muốn hiện giờ thì tự chia 60.
    phut_tra_kq_tb: float | int | None = None
