"""Truy vấn /patient-flow — mart flow_daily (DM), 3 trạng thái khám."""

from ...common.repository import BaseKcbRepository


class PatientFlowRepository(BaseKcbRepository):
    def patient_flow(self, ngay: str | None):
        return self._q(
            f"SELECT ngay, trang_thai_kham_id, trang_thai_kham_desc AS stage, "
            f"       so_luong AS count "
            f"FROM {self.dm.table('flow_daily')} {self._ngay_filter_dm('flow_daily', ngay)} "
            f"ORDER BY trang_thai_kham_id", None)
