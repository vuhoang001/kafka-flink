"""Contract /status-breakdown — số lượt khám theo từng trạng thái, gộp nhiều
chiều (khám / xét nghiệm / cột mốc) vào một danh sách phẳng để vẽ bar chart."""

from ...common.schemas import ApiModel


class StatusBreakdownRow(ApiModel):
    nhom: str      # chiều dữ liệu: "Trạng thái khám" · "Xét nghiệm" · "Cột mốc"
    status: str    # nhãn trạng thái (trục của bar chart)
    total: int = 0
    thu_tu: int = 0  # thứ tự hiển thị trong nhóm (theo id dim, không theo count)
