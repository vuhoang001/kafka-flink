"""Contract /inpatients — đúng các trường của câu truy vấn silver."""

from ...common.schemas import ApiModel


class InpatientRow(ApiModel):
    # Khoá DUY NHẤT của dòng (grain = 1 đợt điều trị). `ma_benh_nhan` KHÔNG duy
    # nhất — một BN có nhiều đợt — nên đừng dùng nó làm rowKey ở FE.
    luot_dieu_tri_id: str
    ma_benh_nhan: str
    ten_benh_nhan: str
    ten_phong_ban: str
    time_nhap_vien_dt: str          # ISO-8601
    alos: int = 0
    ten_trang_thai_dt: str
    is_nguy_kich: bool = False
