"""Truy vấn /emergency-cases — mart emergency_cases (DM). time_* là varchar ISO."""

from ...common.repository import BaseKcbRepository


class EmergencyCasesRepository(BaseKcbRepository):
    def emergency_cases(self, ngay: str | None, limit: int):
        return self._q(
            f"SELECT so_kham_benh_id AS id, "
            f"       ten_benh_nhan   AS patient, "
            f"       ten_bac_si      AS doctor, "
            f"       CAST(NULL AS varchar) AS triage, "
            f"       CASE WHEN time_hoan_thanh IS NULL THEN NULL "
            f"            ELSE CAST(date_diff('minute', "
            f"                 from_iso8601_timestamp(time_dang_ky_kham), "
            f"                 from_iso8601_timestamp(time_hoan_thanh)) AS varchar) || ' phút' "
            f"       END AS waiting, "
            f"       CASE WHEN time_hoan_thanh IS NULL THEN 'Đang xử lý' "
            f"            ELSE 'Đã hoàn thành' END AS status, "
            f"       ngay, ma_benh_nhan, ma_nhan_vien, ma_phong_ban, ten_phong_ban, "
            f"       time_dang_ky_kham, time_hoan_thanh "
            f"FROM {self.dm.table('emergency_cases')} {self._ngay_filter_dm('emergency_cases', ngay)} "
            f"ORDER BY time_dang_ky_kham DESC LIMIT {limit}", [])
