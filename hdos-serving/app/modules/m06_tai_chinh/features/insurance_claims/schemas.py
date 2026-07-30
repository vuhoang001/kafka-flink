"""Contract /insurance-claims — dùng `HoSoBhytRow` chia sẻ với /billing-alerts."""

from pydantic import Field

from ...common.schemas import ApiModel, HoSoBhytRow


class ClaimRow(HoSoBhytRow):
    """Một hồ sơ BHYT chưa hoàn tất.

    `hanh_dong` / `muc_do` là quy tắc HIỂN THỊ đã áp ở service (Nộp · Sửa ·
    Re-submit · Chờ BHXH) — front-end KHÔNG tự suy lại, nếu không hai bên trôi
    khác nhau và bảng tô màu một kiểu còn báo cáo nói một kiểu.
    """

    nhan_benh: str | None = None       # "K51.0 - Viêm loét toàn bộ đại tràng mãn tính"
    ly_do: str | None = None           # cột "Lý do" của spec = mô tả lỗi RPA
    hanh_dong: str | None = None       # Nộp | Sửa | Re-submit | Chờ BHXH
    muc_do: str | None = None          # success | warning | critical | info


class TrangThaiChip(ApiModel):
    ma_trang_thai: str
    mo_ta: str | None = None
    so_luong: int = 0


class ClaimPage(ApiModel):
    """Một trang hồ sơ đang xử lý + ngữ cảnh tháng đang xem.

    `tong_de_nghi` là số tiền ĐANG TREO ở cơ quan bảo hiểm, cộng theo CÙNG bộ lọc
    với `items` — lọc một khoa mà con số vẫn của toàn viện thì nó vô nghĩa.
    """

    items: list[ClaimRow] = Field(default_factory=list)
    total: int = 0
    limit: int = 20
    offset: int = 0
    thang: str | None = None           # '2026-07'
    nhan: str | None = None            # 'tháng 07/2026'
    trang_thai: str | None = None      # bộ lọc đang bật
    ma_phong_ban: str | None = None
    tong_de_nghi: float = 0
    tong_de_nghi_nhan: str | None = None
    tong_rui_ro: float = 0
    theo_trang_thai: list[TrangThaiChip] = Field(default_factory=list)
