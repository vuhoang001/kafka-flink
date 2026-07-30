"""Pydantic models DÙNG CHUNG giữa nhiều nghiệp vụ m07.

Chỉ đặt ở đây những model bị CHIA SẺ. Model riêng của một nghiệp vụ đặt trong
`features/<ten>/schemas.py`.

`MatHangRow` nằm đây vì bảng danh sách tồn kho và drawer chi tiết phải hiện CÙNG
một bộ thuộc tính mặt hàng — drawer chỉ thêm phần lô. Một model chung để hai chỗ
không bao giờ trôi khác nhau.
"""

from pydantic import BaseModel, ConfigDict


class ApiModel(BaseModel):
    """Base: giữ trường phụ (extra) để không cắt dữ liệu repo trả kèm."""

    model_config = ConfigDict(extra="allow")


class KpiCard(ApiModel):
    label: str
    value: int | float | str = 0
    trend: str | None = None
    status: str | None = None
    unit: str | None = None


class MatHangRow(ApiModel):
    """Một mặt hàng trong bảng tồn kho.

    Tên trường giữ ĐÚNG bộ mà front-end M07 đang đọc (`name`, `abc_ved`,
    `current`, `min`, `expiry`, `status`) — đổi tên ở đây là vỡ Zod và trắng cả
    trang. Các trường THÊM (`ma_thuoc_vtyt`, `don_vi_tinh`, `so_lo_con_ton`) là
    phần spec đòi mà bản mock cũ không có.
    """

    ma_thuoc_vtyt: str
    name: str
    # "A-V" / "B-E" / "–-N" — ghép ABC với VEN. Mặt hàng chưa phân loại thì phần
    # tương ứng là "–", KHÔNG bỏ trống cả ô: ô trống trên bảng đọc như lỗi render,
    # còn "–" nói rõ là chưa phân loại.
    abc_ved: str
    ma_nhom_abc: str | None = None
    ma_nhom_ven: str | None = None
    # numeric, KHÔNG phải int: đơn vị chia lẻ (0,5 chai) là có thật, ép int là mất
    # phần thập phân một cách im lặng.
    current: float = 0
    min: float | None = None
    don_vi_tinh: str | None = None
    # Hạn SỚM NHẤT trong các lô CÒN TỒN (FEFO), ISO 'YYYY-MM-DD'. None = không còn
    # lô nào có tồn, hoặc hàng không có hạn.
    expiry: str | None = None
    so_ngay_con_han: int | None = None
    so_lo_con_ton: int = 0
    status: str = "OK"               # OUT / LOW / OK
