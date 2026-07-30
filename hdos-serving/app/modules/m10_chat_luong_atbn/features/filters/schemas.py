"""Contract /filters."""

from pydantic import Field

from ...common.schemas import ApiModel, KyOption


class PhanOption(ApiModel):
    ma_phan: str
    ten_phan: str | None = None
    so_tieu_chi: int | None = None


class PhongBanOption(ApiModel):
    ma_phong_ban: str
    ten_phong_ban: str | None = None


class ChiTieuOption(ApiModel):
    ma_chi_tieu: str
    ten_chi_tieu: str | None = None
    nhom_chi_tieu: str | None = None


class MucSuCoOption(ApiModel):
    ma_loai_su_co: str
    mo_ta: str | None = None


class TrangThaiRcaOption(ApiModel):
    ma_trang_thai: str
    mo_ta: str | None = None
    la_da_dong: bool = False


class QualityFilters(ApiModel):
    """Mọi dropdown của màn Chất lượng trong một lần gọi.

    HAI DANH SÁCH KỲ RIÊNG BIỆT, cố ý: 83 tiêu chí chấm theo QUÝ, giám sát nhiễm
    khuẩn theo THÁNG. Trộn vào một dropdown thì người dùng chọn "2026-M07" cho
    biểu đồ 83 tiêu chí và thấy bảng rỗng.

    Danh sách rỗng = chưa đọc được HOẶC chưa có dữ liệu — front-end ẩn bộ lọc đó
    thay vì hiện một dropdown không có gì để chọn.
    """

    ky_quy: list[KyOption] = Field(default_factory=list)
    ky_thang: list[KyOption] = Field(default_factory=list)
    thang_su_co: list[str] = Field(default_factory=list)     # ['2026-07', '2026-06', …]
    phan_tieu_chi: list[PhanOption] = Field(default_factory=list)
    phong_ban_ksnk: list[PhongBanOption] = Field(default_factory=list)
    chi_tieu_ksnk: list[ChiTieuOption] = Field(default_factory=list)
    muc_su_co: list[MucSuCoOption] = Field(default_factory=list)
    trang_thai_rca: list[TrangThaiRcaOption] = Field(default_factory=list)
