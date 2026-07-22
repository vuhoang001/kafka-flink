"""Truy vấn /silver/flow-daily — lượt khám theo ngày (tách trạng thái) từ fact silver."""

from ...common.repository import BaseKcbRepository


class SilverFlowDailyRepository(BaseKcbRepository):
    def silver_flow_daily(self, limit: int, order: str):
        return self._q(
            f"SELECT date(time_dang_ky_kham)              AS date_key, "
            f"       count(*)                             AS so_luot_kham, "
            f"       count_if(trang_thai_kham_id = 1)     AS dang_cho, "
            f"       count_if(trang_thai_kham_id = 2)     AS dang_kham, "
            f"       count_if(trang_thai_kham_id = 3)     AS da_kham "
            f"FROM {self.silver.table('fact_kham_chua_benh')} "
            f"GROUP BY date(time_dang_ky_kham) "
            f"ORDER BY 1 {order.upper()} LIMIT {limit}", [])
