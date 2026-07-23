"""Truy vấn /bed-census — census giường theo NGÀY (gold thật).

Khác `bed_occupancy()` (một ngày, cắt theo khoa), câu ở đây gom theo `date_key`
để vẽ đường xu hướng. Vẫn đúng hai cái bẫy của fact_bed_stay: count(DISTINCT
patientrecordid) chứ không count(*) (5.2 dòng/BN), và bỏ ngày mới nhất vì nó bị
cắt giữa chừng.
"""

from ...common.repository import WARD, BaseNoiTruRepository


class BedCensusRepository(BaseNoiTruRepository):
    def total_beds(self) -> int | None:
        """Tổng giường kế hoạch của các khoa nội trú (mẫu số của BOR)."""
        rows = self._q(
            f"SELECT CAST(sum(d.so_giuong) AS integer) AS tong "
            f"FROM {self.gold.table('dim_department')} d WHERE {WARD}", None)
        return rows[0]["tong"] if rows and rows[0]["tong"] else None

    def census_daily(self, days: int) -> list[dict]:
        """`days` ngày gần nhất (mới → cũ), mỗi ngày: số BN có mặt + vào + ra."""
        return self._q(
            f"SELECT CAST(b.date_key AS varchar) AS ngay, "
            f"       CAST(count(DISTINCT b.patientrecordid) AS integer) AS dang_dung, "
            f"       CAST(count(DISTINCT CASE WHEN date(b.ngayvao) = CAST(b.date_key AS date) "
            f"            THEN b.patientrecordid END) AS integer) AS nhap_vien, "
            f"       CAST(count(DISTINCT CASE WHEN date(b.ngayra) = CAST(b.date_key AS date) "
            f"            THEN b.patientrecordid END) AS integer) AS xuat_vien "
            f"FROM {self.gold.table('fact_bed_stay')} b "
            f"JOIN {self.gold.table('dim_department')} d ON d.departmentid = b.departmentid "
            f"WHERE {WARD} "
            f"  AND b.date_key <= ({self._census_date_sql}) "
            f"GROUP BY b.date_key "
            f"ORDER BY b.date_key DESC "
            f"LIMIT {int(days)}", [])
