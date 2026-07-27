"""Pydantic models DÙNG CHUNG giữa nhiều nghiệp vụ m04.

Chỉ đặt ở đây những model bị CHIA SẺ. Model riêng của một nghiệp vụ đặt trong
`features/<ten>/schemas.py`.

`CaMoRow` nằm đây vì spec yêu cầu BA danh sách (ca mổ hôm nay · ca có tai biến ·
ca tử vong) hiện ĐÚNG CÙNG bộ cột. Một model chung để ba bảng không bao giờ trôi
khác nhau — thêm cột thì cả ba cùng có.
"""

from pydantic import BaseModel, ConfigDict


class ApiModel(BaseModel):
    """Base: giữ trường phụ (extra) để không cắt dữ liệu repo trả kèm."""

    model_config = ConfigDict(extra="allow")


class KpiCard(ApiModel):
    label: str
    # Card "Ca mổ hôm nay" trả chuỗi "16/20" (đã thực hiện / tổng), các card còn
    # lại trả số — nên value phải nhận cả hai.
    value: int | float | str = 0
    trend: str | None = None
    status: str | None = None
    unit: str | None = None


class CaMoRow(ApiModel):
    """Một ca mổ trong bảng chi tiết — bộ cột spec yêu cầu cho cả 3 danh sách."""

    id: str                          # ca_phau_thuat_id (rowKey phía FE)
    ngay_thuc_hien: str | None = None   # ISO datetime, mốc BẮT ĐẦU mổ
    time_ket_thuc: str | None = None    # ISO datetime; NULL = ca CHƯA đóng
    # "Đang mổ" / "Đã kết thúc" — suy từ `time_ket_thuc_phau_thuat`, KHÔNG lấy
    # `ma_trang_thai_phong_mo` (bẫy #4 ở common/repository.py: mã đó là ảnh chụp
    # lúc ghi ca, còn ca chưa đóng mới là sự thật hiện tại).
    trang_thai: str = "Đã kết thúc"
    ma_benh_nhan: str
    ten_benh_nhan: str
    ten_dich_vu: str
    ten_phong_mo: str | None = None
    # Kíp mổ — 3 vai trò spec yêu cầu. None = ca chưa phân công vai trò đó.
    bac_si_chinh: str | None = None
    bac_si_gay_me: str | None = None
    dieu_duong: str | None = None
    # Mô tả lấy từ dim (KHÔNG phải mã): "Không" / "Tai biến do phẫu thuật" / …
    # Với danh sách tai biến & tử vong thì đây là cột phân loại của bảng.
    mo_ta_tai_bien: str | None = None
    mo_ta_tu_vong: str | None = None
