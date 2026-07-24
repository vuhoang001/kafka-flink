"""Contract /inpatients — đúng các trường của câu truy vấn silver."""

from ...common.schemas import ApiModel


class InpatientRow(ApiModel):
    ma_benh_nhan: str
    ten_benh_nhan: str
    ten_phong_ban: str
    time_nhap_vien_dt: str          # ISO-8601
    alos: int = 0
    ten_trang_thai_dt: str
    is_nguy_kich: bool = False
