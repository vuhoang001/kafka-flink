"""Contract 3 endpoint mart partner.

Giữ NGUYÊN tên trường mart trả về (`ten_thuoc`, `doanh_thu_thuoc`, …) chứ không
đổi sang bộ tên của `dim_thuoc_vtyt`: đổi tên ở đây tạo ảo giác hai nguồn là một,
trong khi chúng không join được với nhau (xem `partner_marts/repository.py`).
"""

from ...common.schemas import ApiModel


class TonKhoPartnerRow(ApiModel):
    ten_thuoc: str
    don_vi_tinh: str | None = None
    ton_kho: float = 0


class DoanhThuDuocRow(ApiModel):
    date_key: str | None = None       # mart khai kiểu DATE → ISO string qua _jsonify
    year: int | None = None
    month: int | None = None
    so_phieu: int = 0
    doanh_thu_thuoc: float = 0


class TieuThuRow(ApiModel):
    ten_thuoc: str
    hoat_chat: str | None = None
    tong_so_luong: float = 0
    tong_tien: float = 0
