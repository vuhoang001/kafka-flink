"""Business logic /los-detail — LOS từng khoa + so sánh với mặt bằng toàn viện.

`los_toan_vien` là trung bình CÓ TRỌNG SỐ theo số đợt điều trị — đúng công thức
card KPI. Lấy trung bình cộng của các khoa sẽ ra số khác (khoa 500 đợt và khoa
1900 đợt không thể cân bằng nhau) và drawer sẽ mâu thuẫn với tile ngay phía trên.
"""

from app.shared import gold

from ... import data
from ...common.pagination import paginate
from ...common.status import los_status
from .repository import LosDetailRepository

# Số đợt tối thiểu để trung bình có nghĩa. Warehouse có những phòng khám nhỏ
# (67 đợt, LOS 21.5 ngày) — nhiễu trên vài ca nhưng đủ cao để chiếm đầu bảng và
# nuốt hết thang của các khoa 800–1900 đợt. Khớp `LOS_MIN_CASES` bên FE.
DEFAULT_MIN_CASES = 100

SORTS = {
    "los": lambda r: -r["los_trung_binh"],
    "cases": lambda r: -r["so_dot_dieu_tri"],
    "name": lambda r: r["departmentname"],
}


def _weighted_avg(rows: list[dict]) -> float | None:
    tong_dot = sum(r["so_dot_dieu_tri"] for r in rows)
    if not tong_dot:
        return None
    return round(sum(r["so_dot_dieu_tri"] * r["los_trung_binh"] for r in rows) / tong_dot, 1)


class LosDetailService:
    def __init__(self, repo: LosDetailRepository):
        self.repo = repo

    def los_detail(self, page, page_size, q, min_cases, sort) -> dict:
        nguong = DEFAULT_MIN_CASES if min_cases is None else min_cases

        real = self.repo.los_detail(nguong)
        if real:
            rows, nguon = [dict(r) for r in real], "gold"
        else:
            rows = [dict(r) for r in data.LOS_DETAIL if r["so_dot_dieu_tri"] >= nguong]
            nguon = "mock"

        los_toan_vien = _weighted_avg(rows)
        tong_dot = sum(r["so_dot_dieu_tri"] for r in rows)

        for r in rows:
            r["status"] = los_status(r["los_trung_binh"])
            r["chenh_lech"] = (
                round(r["los_trung_binh"] - los_toan_vien, 1)
                if los_toan_vien is not None else None
            )

        if q:
            needle = gold.safe_str(q).lower()
            rows = [r for r in rows if needle in r["departmentname"].lower()]
        rows.sort(key=SORTS.get(sort, SORTS["los"]))

        return paginate(
            rows, page, page_size,
            los_toan_vien=los_toan_vien,
            tong_dot_dieu_tri=tong_dot,
            min_cases=nguong,
            nguon=nguon,
        )
