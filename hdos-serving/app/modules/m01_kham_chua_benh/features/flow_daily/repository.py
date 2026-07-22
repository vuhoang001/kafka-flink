"""Truy vấn /flow-daily — mart flow_daily (DM), tách theo trạng thái khám."""

from ...common.repository import BaseKcbRepository


class FlowDailyRepository(BaseKcbRepository):
    def flow_daily(self, from_d: str | None, to_d: str | None, limit: int, order: str):
        conds = []
        if from_d:
            conds.append(f"ngay >= DATE '{from_d}'")
        if to_d:
            conds.append(f"ngay <= DATE '{to_d}'")
        where = f"WHERE {' AND '.join(conds)} " if conds else ""
        return self._q(
            f"SELECT ngay AS date_key, "
            f"       year(ngay)  AS year, "
            f"       month(ngay) AS month, "
            f"       sum(so_luong) AS so_luot_kham, "
            f"       CAST(NULL AS bigint) AS so_benh_nhan, "
            f"       sum(if(trang_thai_kham_id = 1, so_luong, 0)) AS dang_cho, "
            f"       sum(if(trang_thai_kham_id = 2, so_luong, 0)) AS dang_kham, "
            f"       sum(if(trang_thai_kham_id = 3, so_luong, 0)) AS da_kham "
            f"FROM {self.dm.table('flow_daily')} {where}"
            f"GROUP BY ngay ORDER BY ngay {order.upper()} "
            f"LIMIT {limit}", [])
