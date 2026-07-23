"""Contract /silver/visits-by-department — tải theo khoa tính từ fact silver.

Model RIÊNG chứ không dùng `VisitByDepartment` chia sẻ nữa: tên trường ở đây bám
ĐÚNG tên cột trong câu SQL (ma_phong_ban / ten_phong_ban / so_luot / …) để bảng
trên UI trace 1-1 về query, còn model chia sẻ giữ tên cũ (departmentname /
so_chi_dinh) cho nhánh DM.
"""

from ...common.schemas import ApiModel


class DepartmentLoad(ApiModel):
    ma_phong_ban: str | None = None
    ten_phong_ban: str | None = None   # null nếu mã khoa không có trong dim_phong_ban
    so_luot: int = 0
    dang_cho: int = 0                  # lượt chưa được gọi vào khám
    cho_tb_phut: int | None = None
    cho_max_phut: int | None = None


__all__ = ["DepartmentLoad"]
