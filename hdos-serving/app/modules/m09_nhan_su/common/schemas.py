"""Pydantic models DÙNG CHUNG giữa nhiều nghiệp vụ m09.

Chỉ đặt ở đây những model bị CHIA SẺ. Model riêng của một nghiệp vụ đặt trong
`features/<ten>/schemas.py`.

`ChungChiRow` nằm đây vì bảng "Giám sát tuân thủ" (tab Tổng quan) và bảng "Chứng
chỉ sắp hết hạn" (tab Credentialing) hiện HAI LÁT CẮT của cùng một bản ghi chứng
chỉ — một model chung để hai chỗ không bao giờ trôi khác nhau (bài học
`HoSoBhytRow` bên M06, `MatHangRow` bên M07, `TieuChiRow` bên M10).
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


class ChungChiRow(ApiModel):
    """Một tờ chứng chỉ của một nhân viên — dùng cho cả hai bảng nói trên.

    `so_ngay_con_lai` ÂM nghĩa là ĐÃ QUÁ HẠN, không phải lỗi dấu — giữ nguyên dấu
    để bảng sắp xếp được "quá hạn lâu nhất lên đầu" bằng chính cột này. Kẹp về 0
    thì mọi hồ sơ quá hạn trông giống hệt nhau và mất luôn thứ tự ưu tiên.

    `so_ngay_con_lai` để None khi `ngay_het_han` NULL = chứng chỉ VÔ THỜI HẠN.
    None là "không áp dụng", khác hẳn 0 ("hết hạn hôm nay") — trả 0 thì một chứng
    chỉ vĩnh viễn nhảy lên đầu danh sách cảnh báo.
    """

    ma_nhan_vien: str
    ten_nhan_vien: str | None = None
    vai_tro: str | None = None
    ma_phong_ban: str | None = None
    ten_phong_ban: str | None = None
    id_chung_chi: str | None = None
    ma_loai_chung_chi: str | None = None
    ten_loai_chung_chi: str | None = None
    ma_so_chung_chi: str | None = None
    ngay_cap: str | None = None
    ngay_het_han: str | None = None          # None = vô thời hạn
    so_ngay_con_lai: int | None = None       # ÂM = quá hạn; None = vô thời hạn
    trang_thai: str | None = None            # Còn hạn | Sắp hết hạn | Quá hạn
    tone: str | None = None                  # success | warning | critical
    co_con_hieu_luc: bool | None = None
