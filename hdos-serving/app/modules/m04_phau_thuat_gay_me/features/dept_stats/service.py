"""Business logic /stats-by-department — thống kê mổ theo khoa.

Chỉ chuẩn hoá tên cột mart (`departmentname`, `phut_mo_tb`) sang tên có nghĩa cho
FE. KHÔNG tính thêm tỷ lệ ở đây: mart cho số tuyệt đối theo TOÀN KỲ dữ liệu, chia
ra phần trăm rồi đặt cạnh các card "hôm nay" là mời người đọc so hai kỳ khác nhau.
"""

from .repository import DeptStatsRepository


class DeptStatsService:
    def __init__(self, repo: DeptStatsRepository):
        self.repo = repo

    def stats(self) -> list[dict]:
        rows = self.repo.theo_khoa()
        if not rows:
            return []
        return [
            {
                "ten_khoa": r.get("departmentname") or "—",
                "so_ca_mo": r.get("so_ca_mo") or 0,
                "phut_mo_tb": r.get("phut_mo_tb") or 0,
                "so_tai_bien": r.get("so_tai_bien") or 0,
                "so_tu_vong": r.get("so_tu_vong") or 0,
            }
            for r in rows
        ]
