"""Truy vấn /stats-by-department — mart tổng hợp theo khoa (GOLD)."""

from ...common.repository import BasePhauThuatRepository


class DeptStatsRepository(BasePhauThuatRepository):
    def theo_khoa(self) -> list[dict] | None:
        """`mart_surgery_stats` của partner — số ca / thời lượng / tai biến / tử vong.

        Nghiệp vụ DUY NHẤT của m04 đọc GOLD chứ không đọc silver. Tính lại từ
        `fact_phau_thuat` là làm được, nhưng mart này đã có sẵn và là con số hai bên
        vẫn đối chiếu với nhau — tự tính một bản song song thì sớm muộn hai bên lệch
        và không ai biết bản nào đúng.

        Tên bảng ghi ĐỦ schema qua `self.gold.table()`. Router cũ viết tên trơn
        (`FROM mart_surgery_stats`) và dựa vào catalog/schema mặc định của session;
        đổi TRINO_CATALOG một cái là hỏng ngầm.
        """
        return self._q(
            f"SELECT departmentname, so_ca_mo, phut_mo_tb, so_tai_bien, so_tu_vong "
            f"FROM {self.gold.table('mart_surgery_stats')} "
            f"ORDER BY so_ca_mo DESC", None)
