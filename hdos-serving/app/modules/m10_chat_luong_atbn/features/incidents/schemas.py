"""Contract /incidents."""

from pydantic import Field

from ...common.schemas import ApiModel


class IncidentRow(ApiModel):
    """Một sự cố y khoa / near-miss.

    `deadline_label` là thứ giao diện HIỆN trong ô Deadline, đã áp quy tắc DONE ở
    service — front-end không tự suy lại, nếu không hai bên sẽ trôi khác nhau.
    `qua_han` đi kèm để tô màu; `time_deadline` giữ giá trị thô cho tooltip.
    """

    id_su_co: str
    phan_loai_su_co: str | None = None    # "Sự cố" | "Near-miss"
    ma_loai_su_co: str | None = None      # NC0 | NC1 | NC2 | NC3
    mo_ta_muc_do: str | None = None       # mô tả mức NC (từ danh mục)
    mo_ta_su_co: str | None = None        # diễn giải sự cố (từ fact) — KHÁC mo_ta_muc_do
    ma_phong_ban: str | None = None
    ten_phong_ban: str | None = None
    ma_trang_thai: str | None = None
    trang_thai_rca: str | None = None
    da_dong: bool = False
    time_ghi_nhan: str | None = None
    time_deadline: str | None = None
    deadline_label: str | None = None     # "DONE" | "25/07" | "20/07 · quá hạn"
    qua_han: bool = False


class IncidentPage(ApiModel):
    """Một trang sổ sự cố + ngữ cảnh tháng đang xem.

    `qua_han` ở cấp envelope đếm theo CÙNG bộ lọc với `items` — lọc một mức NC mà
    cảnh báo vẫn là của cả tháng thì người dùng đi tìm những dòng không có trong bảng.
    """

    items: list[IncidentRow] = Field(default_factory=list)
    total: int = 0
    limit: int = 20
    offset: int = 0
    thang: str | None = None              # '2026-07'
    thang_label: str | None = None        # 'tháng 07/2026'
    ma_loai_su_co: str | None = None      # bộ lọc mức NC đang bật
    ma_trang_thai: str | None = None      # bộ lọc trạng thái RCA đang bật
    qua_han: int = 0                      # số hồ sơ quá hạn CHƯA đóng, theo bộ lọc
