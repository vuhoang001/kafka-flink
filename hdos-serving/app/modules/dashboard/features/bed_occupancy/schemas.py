"""Contract /bed-occupancy — biểu đồ "Công suất giường theo khoa" (spec 10–13).

Bốn sub chỉ số của spec map thẳng vào bốn trường:
  • "Tên Khoa"                      → name
  • "Số giường kế hoạch"            → beds
  • "Số giường đang sử dụng thực tế" → occupied
  • "Tỷ lệ sử dụng giường"          → bor_pct

Giữ NGUYÊN tên trường (name/beds/occupied/type/bor_pct) của endpoint cũ: front-end
đã parse đúng khuôn này bằng `bedOccupancyResponseSchema`, đổi tên trường ở đây là
làm vỡ Zod và trắng cả màn hình.
"""

from ...common.schemas import DepartmentBed


class BedOccupancyRow(DepartmentBed):
    # info / success / warning / critical — cùng thang với dòng khoa của M02.
    status: str | None = None


__all__ = ["BedOccupancyRow"]
