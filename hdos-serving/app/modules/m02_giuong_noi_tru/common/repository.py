"""Base repository dùng chung cho mọi nghiệp vụ m02.

Giữ `db` (nguồn thực thi) + nguồn dữ liệu + các FRAGMENT SQL lặp lại (ngày census,
điều kiện "có mặt", lọc khoa nội trú) và 2 truy vấn nền mà nhiều nghiệp vụ đều
cần (công suất giường theo khoa, LOS toàn viện). Repository của từng nghiệp vụ kế
thừa class này rồi chỉ thêm câu query riêng của nó.

⚠️ SONG TRÙNG CÓ CHỦ Ý với `app/shared/gold.py`: file đó vẫn phục vụ Executive
Dashboard (hàm module-level, không tiêm được Database). Ở đây SQL đi qua
`self.db` + `self.gold` để m02 có seam đổi nguồn/test như m01. Sửa công thức
census/BOR thì phải sửa CẢ HAI — đừng để lệch.

BA CÁI BẪY của dữ liệu giường (chép từ gold.py, đừng lặp lại):

1. `ngayra IS NULL` KHÔNG phải "đang nằm viện". 81/58810 dòng có ngayra NULL và
   **ngayvao cũng NULL** → bản ghi rác. Dùng nó ra BOR 10%, sai hoàn toàn. Phải
   dùng census: có mặt tại thời điểm D.

2. `fact_bed_stay` là 1 dòng / 1 LẦN NẰM GIƯỜNG, không phải 1 dòng / bệnh nhân —
   trung bình 5.2 dòng mỗi bệnh nhân (chuyển giường, chuyển khoa). count(*) ra
   BOR 125–146%. Phải count(DISTINCT patientrecordid).

3. Ngày MỚI NHẤT bị cắt giữa chừng (census tụt còn 50%) → lấy ngày đầy đủ gần
   nhất = max(date_key) LOẠI TRỪ chính nó.
"""

from typing import Any

from app.core.database import Database
from app.core.sources import NoiTruSources

# Khoa nội trú = có so_giuong > 0 (13/37 khoa). Khoa ngoại trú phải loại: riêng
# "Khoa khám bệnh" có 40,459 đợt LOS 0 ngày, để lẫn vào là mọi trung bình toàn
# viện thành vô nghĩa (LOS toàn viện tụt từ 3.6 xuống 1.0 ngày).
WARD = "d.so_giuong > 0"


class BaseNoiTruRepository:
    def __init__(self, db: Database, sources: NoiTruSources):
        self.db = db
        self.gold = sources.gold
        self.dm = sources.dm
        self.silver = sources.silver

    def _q(self, sql: str, fallback: Any):
        return self.db.query_or(sql, fallback)

    # ── Fragment SQL ─────────────────────────────────────────────────────────
    @property
    def _census_date_sql(self) -> str:
        """Ngày dữ liệu ĐẦY ĐỦ gần nhất — xem bẫy #3."""
        t = self.gold.table("fact_bed_stay")
        return f"SELECT max(date_key) AS d FROM {t} WHERE date_key < (SELECT max(date_key) FROM {t})"

    @property
    def _present(self) -> str:
        """Bệnh nhân CÓ MẶT tại ngày census `cd.d`: vào trước hết ngày, chưa ra
        trước đầu ngày."""
        return (
            "b.ngayvao < CAST(cd.d AS timestamp) + INTERVAL '1' DAY "
            "AND (b.ngayra IS NULL OR b.ngayra >= CAST(cd.d AS timestamp))"
        )

    # ── Truy vấn nền (nhiều nghiệp vụ dùng) ──────────────────────────────────
    def census_date(self) -> str | None:
        """Ngày census dạng ISO ('2026-06-03'). None nếu chưa đọc được."""
        rows = self._q(self._census_date_sql, None)
        return str(rows[0]["d"]) if rows and rows[0]["d"] else None

    def bed_occupancy(self) -> list[dict]:
        """Công suất giường theo khoa tại ngày census — số thật.

        beds     = dim_department.so_giuong
        occupied = số BỆNH NHÂN (distinct) có mặt tại khoa đó ngày census
        """
        return self._q(
            f"WITH cd AS ({self._census_date_sql}) "
            f"SELECT d.departmentname AS name, "
            f"       CAST(d.so_giuong AS integer) AS beds, "
            f"       CAST(count(DISTINCT b.patientrecordid) AS integer) AS occupied "
            f"FROM {self.gold.table('dim_department')} d "
            f"CROSS JOIN cd "
            f"LEFT JOIN {self.gold.table('fact_bed_stay')} b "
            f"       ON b.departmentid = d.departmentid AND {self._present} "
            f"WHERE {WARD} "
            f"GROUP BY d.departmentname, d.so_giuong "
            f"ORDER BY count(DISTINCT b.patientrecordid) DESC", [])

    def los_noi_tru(self) -> float | None:
        """LOS trung bình toàn viện — CHỈ khoa nội trú (xem WARD)."""
        rows = self._q(
            f"SELECT round(sum(l.so_dot_dieu_tri * l.los_trung_binh) "
            f"           / nullif(sum(l.so_dot_dieu_tri), 0), 1) AS los "
            f"FROM {self.gold.table('mart_inpatient_los')} l "
            f"JOIN {self.gold.table('dim_department')} d "
            f"     ON d.departmentname = l.departmentname "
            f"WHERE {WARD}", None)
        return rows[0]["los"] if rows else None
