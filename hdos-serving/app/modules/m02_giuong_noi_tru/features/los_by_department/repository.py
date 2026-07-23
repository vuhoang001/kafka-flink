"""Truy vấn /los-by-department — mart_inpatient_los × dim_department (gold thật)."""

from ...common.repository import WARD, BaseNoiTruRepository


class LosByDepartmentRepository(BaseNoiTruRepository):
    def los_by_department(self, dept_esc, inpatient_only: bool, min_cases: int) -> list[dict]:
        conds = []
        if dept_esc:
            conds.append(f"lower(l.departmentname) LIKE lower('%{dept_esc}%')")
        if min_cases:
            conds.append(f"l.so_dot_dieu_tri >= {int(min_cases)}")
        if inpatient_only:
            conds.append(WARD)
        where = f"WHERE {' AND '.join(conds)} " if conds else ""
        return self._q(
            f"SELECT l.departmentname, l.so_dot_dieu_tri, l.los_trung_binh "
            f"FROM {self.gold.table('mart_inpatient_los')} l "
            f"LEFT JOIN {self.gold.table('dim_department')} d "
            f"     ON d.departmentname = l.departmentname "
            f"{where}ORDER BY l.los_trung_binh DESC", [])
