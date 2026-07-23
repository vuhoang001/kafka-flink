"""Truy vấn /los-detail — mart_inpatient_los, CHỈ khoa nội trú.

Khác /los-by-department (endpoint cho card LOS theo khoa, tham số mở): ở đây
`inpatient_only` là CỐ ĐỊNH. Drawer mở ra từ card "LOS trung bình" — con số toàn
viện trên card chỉ tính khoa nội trú, nên danh sách bên dưới cũng phải vậy, không
để người dùng bật/tắt rồi thấy hai số khác nhau.
"""

from ...common.repository import WARD, BaseNoiTruRepository


class LosDetailRepository(BaseNoiTruRepository):
    def los_detail(self, min_cases: int) -> list[dict]:
        conds = [WARD]
        if min_cases:
            conds.append(f"l.so_dot_dieu_tri >= {int(min_cases)}")
        return self._q(
            f"SELECT l.departmentname, l.so_dot_dieu_tri, l.los_trung_binh "
            f"FROM {self.gold.table('mart_inpatient_los')} l "
            f"JOIN {self.gold.table('dim_department')} d "
            f"     ON d.departmentname = l.departmentname "
            f"WHERE {' AND '.join(conds)} "
            f"ORDER BY l.los_trung_binh DESC", [])
