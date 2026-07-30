"""Pydantic models DÙNG CHUNG giữa nhiều nghiệp vụ m10.

Chỉ đặt ở đây những model bị CHIA SẺ. Model riêng của một nghiệp vụ đặt trong
`features/<ten>/schemas.py`.

`TieuChiRow` nằm đây vì biểu đồ "Top 10 cần cải thiện" và bảng drill-down của card
83 tiêu chí phải hiện CÙNG một bộ thuộc tính — một model chung để hai chỗ không
bao giờ trôi khác nhau (bài học `MatHangRow` bên M07).
"""

from pydantic import BaseModel, ConfigDict, Field


class ApiModel(BaseModel):
    """Base: giữ trường phụ (extra) để không cắt dữ liệu repo trả kèm."""

    model_config = ConfigDict(extra="allow")


class KpiCard(ApiModel):
    label: str
    value: int | float | str = 0
    trend: str | None = None
    status: str | None = None
    unit: str | None = None


class KyOption(ApiModel):
    """Một kỳ đánh giá cho dropdown lọc."""

    ma_ky: str
    ten_ky: str | None = None
    loai_ky: str | None = None       # QUY | THANG
    la_hien_hanh: bool = False       # kỳ mặc định của màn hình


class TieuChiRow(ApiModel):
    """Một dòng kết quả chấm 83 tiêu chí.

    `diem_toi_da` LẤY TỪ DIM, không hard-code 5: bộ tiêu chí đổi phiên bản là thang
    điểm đổi theo, và lúc đó mọi thanh tiến độ trên giao diện sai một lượt mà không
    có gì báo.

    `diem` để None khi tiêu chí CHƯA CHẤM hoặc KHÔNG ÁP DỤNG — hai chuyện khác
    nhau, phân biệt bằng `co_du_lieu` + `ghi_chu`. Trả 0 thay cho None là biến
    "chưa chấm" thành "chấm 0 điểm", tức là bịa một kết quả rất xấu.
    """

    ma_tieu_chi: str
    ten_tieu_chi: str | None = None
    ma_phan: str | None = None
    ten_phan: str | None = None
    ma_chuong: str | None = None
    diem: float | None = None
    diem_toi_da: int | None = None
    co_du_lieu: bool = True
    nguon_du_lieu: str | None = None
    ghi_chu: str | None = None


class ChiTieuKsnkRow(ApiModel):
    """Một chỉ tiêu KSNK trong kỳ — dùng cho cả biểu đồ lẫn bảng drill-down.

    `ty_le` LUÔN được TÍNH LẠI từ `tu_so`/`mau_so` × `he_so_quy_doi`, không lấy cột
    `ty_le` bên gửi: tỷ lệ là số phi cộng nên mọi con số gộp theo khoa/toàn viện
    phải đi từ tử và mẫu. Cột bên gửi chỉ dùng để đối chiếu.

    `dat_nguong` so theo `chieu_tot`: THAP_TOT thì đạt là ≤ ngưỡng, CAO_TOT (vệ
    sinh tay) thì đạt là ≥ ngưỡng.
    """

    ma_chi_tieu: str
    ten_chi_tieu: str | None = None
    nhom_chi_tieu: str | None = None
    ma_phong_ban: str | None = None
    ten_phong_ban: str | None = None
    tu_so: int = 0
    mau_so: int = 0
    ten_tu_so: str | None = None
    ten_mau_so: str | None = None
    he_so_quy_doi: int | None = None
    ty_le: float | None = None
    nguong: float | None = None
    chieu_tot: str | None = None      # THAP_TOT | CAO_TOT
    dat_nguong: bool | None = None
    don_vi_tinh: str | None = None
    diem: float | None = None
    diem_toi_da: int | None = None


class Page(ApiModel):
    """Envelope phân trang dùng chung cho các drawer drill-down.

    ⚠️ `total` là TỔNG SỐ BẢN GHI KHỚP BỘ LỌC, KHÔNG phải số dòng của trang hiện
    tại (`len(items)`). Lấy nhầm thì trang 1 báo "20 tiêu chí" trong khi bộ lọc
    khớp 83.
    """

    items: list = Field(default_factory=list)
    total: int = 0
    limit: int = 20
    offset: int = 0
    ma_ky: str | None = None
    ky_label: str | None = None
