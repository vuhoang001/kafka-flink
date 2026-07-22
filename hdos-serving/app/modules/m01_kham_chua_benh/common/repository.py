"""Base repository dùng chung cho mọi nghiệp vụ m01.

Giữ `db` (nguồn thực thi) + 4 nguồn dữ liệu + các FRAGMENT SQL lặp lại (ngày đăng
ký, phút chờ, ngày mới nhất, filter ngày, đếm tổng). Repository của từng nghiệp vụ
kế thừa class này rồi chỉ thêm câu query riêng của nó.
"""

from typing import Any

from app.core.database import Database
from app.core.sources import KcbSources


class BaseKcbRepository:
    def __init__(self, db: Database, sources: KcbSources):
        self.db = db
        self.silver = sources.silver
        self.silver_dm = sources.silver_dm
        self.polaris_silver = sources.polaris_silver
        self.dm = sources.dm

    def _q(self, sql: str, fallback: Any):
        return self.db.query_or(sql, fallback)

    def _count(self, frm: str, where: str) -> int:
        rows = self._q(f"SELECT count(*) AS total {frm}{where}", None)
        return int(rows[0]["total"]) if rows and rows[0]["total"] else 0

    # ── Fragment cho SILVER_DM (các drawer phân trang) ───────────────────────
    def _ngay_dk_dm(self, col: str = "time_dang_ky_kham") -> str:
        """Ngày đăng ký khám (DATE) trên SILVER_DM."""
        return f"date({self.silver_dm.ts(col)})"

    def _cho_phut_dm(self, alias: str = "") -> str:
        """Phút chờ trên SILVER_DM; lượt chưa vào khám → chờ tới current_timestamp."""
        p = f"{alias}." if alias else ""
        return (
            f"date_diff('minute', {self.silver_dm.ts(f'{p}time_dang_ky_kham')}, "
            f"COALESCE({self.silver_dm.ts(f'{p}time_bat_dau_kham')}, current_timestamp))"
        )

    # ── Fragment cho SILVER (đọc thẳng iceberg ingest) ───────────────────────
    @property
    def _cho_phut_silver(self) -> str:
        return "date_diff('minute', time_dang_ky_kham, time_bat_dau_kham)"

    @property
    def _ngay_moi_silver(self) -> str:
        return f"(SELECT max(date(time_dang_ky_kham)) FROM {self.silver.table('fact_kham_chua_benh')})"

    # ── Fragment cho DM (mart đã tổng hợp) ───────────────────────────────────
    def _ngay_moi_nhat(self, table: str) -> str:
        return f"(SELECT max(ngay) FROM {self.dm.table(table)})"

    def _ngay_filter_dm(self, table: str, ngay: str | None) -> str:
        if ngay:
            return f"WHERE ngay = DATE '{ngay}'"
        return f"WHERE ngay = {self._ngay_moi_nhat(table)}"
