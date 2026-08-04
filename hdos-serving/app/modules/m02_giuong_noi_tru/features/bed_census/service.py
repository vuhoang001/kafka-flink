"""Business logic /bed-census — xu hướng giường đang dùng theo ngày.

Trả về THEO THỨ TỰ MỚI → CŨ (bảng đọc từ trên xuống là gần nhất trước). FE vẽ
đường thì tự đảo lại; đừng đổi thứ tự ở đây kẻo bảng và biểu đồ lệch nhau.
"""

from app.shared.song_song import nap_truoc

from ... import data
from ...common.pagination import paginate
from .repository import BedCensusRepository


class BedCensusService:
    def __init__(self, repo: BedCensusRepository):
        self.repo = repo

    def _rows_from_gold(self, days: int) -> tuple[list[dict], int] | None:
        # Hai truy vấn độc lập, cả hai đều chạy → nạp trước song song.
        nap_truoc(lambda: self.repo.census_daily(days), self.repo.total_beds)

        rows = self.repo.census_daily(days)
        tong_giuong = self.repo.total_beds()
        if not rows or not tong_giuong:
            return None
        return [{**r, "tong_giuong": tong_giuong} for r in rows], tong_giuong

    def bed_census(self, page, page_size, days) -> dict:
        real = self._rows_from_gold(days)
        if real:
            rows, tong_giuong = real
            nguon = "gold"
        else:
            # Mock lưu cũ → mới; đảo lại cho khớp thứ tự của nguồn thật.
            rows = list(reversed(data.BED_CENSUS))[:days]
            tong_giuong = rows[0]["tong_giuong"] if rows else 0
            nguon = "mock"

        # `thay_doi` so với ngày liền TRƯỚC = phần tử KẾ TIẾP trong list (mới→cũ).
        for i, r in enumerate(rows):
            truoc = rows[i + 1]["dang_dung"] if i + 1 < len(rows) else None
            r["thay_doi"] = r["dang_dung"] - truoc if truoc is not None else None
            r["trong"] = max(r["tong_giuong"] - r["dang_dung"], 0)
            r["bor_pct"] = (
                min(round(r["dang_dung"] / r["tong_giuong"] * 100), 100)
                if r["tong_giuong"] else 0
            )

        return paginate(
            rows, page, page_size,
            tong_giuong=tong_giuong,
            census_date=rows[0]["ngay"] if rows else None,
            nguon=nguon,
        )
