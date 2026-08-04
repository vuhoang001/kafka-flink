"""Business logic /bor-by-department — BOR từng khoa, sắp xếp & lọc, kèm tổng
hợp toàn viện.

Tổng hợp (bor_toan_vien / tong_giuong / tong_dang_dung) tính trên TOÀN BỘ khoa
nội trú, KHÔNG theo filter: người dùng mở drawer từ card "BOR toàn viện 71%" nên
con số tổng trong drawer phải là 71%, kể cả khi họ đang gõ tìm một khoa.
"""

from app.shared import gold
from app.shared.song_song import nap_truoc

from ... import data
from ...common.pagination import paginate
from ...common.status import bor_row_status
from .repository import BorByDepartmentRepository

# Cách sắp xếp cho phép. Mặc định `bor`: khoa căng nhất lên đầu — đó là câu hỏi
# người ta mở drawer này để trả lời.
#
# TIÊU CHÍ PHỤ phải GIỐNG HỆT drawer cùng tên của Executive Dashboard
# (`modules/dashboard/features/bor_by_department/service.py` — xem lý do đầy đủ ở
# đó): hai màn hiện CÙNG một danh sách khoa, sắp khác nhau thì người xem so hai
# màn sẽ thấy hàng nhảy chỗ và tưởng số liệu lệch.
SORTS = {
    "bor": lambda r: (-r["bor_pct"], r["free"], r["name"]),
    "free": lambda r: (-r["free"], r["bor_pct"], r["name"]),
    "beds": lambda r: (-r["beds"], -r["bor_pct"], r["name"]),
    "name": lambda r: (r["name"],),
}


class BorByDepartmentService:
    def __init__(self, repo: BorByDepartmentRepository):
        self.repo = repo

    def bor_by_department(self, page, page_size, q, min_bor, sort) -> dict:
        # Hai truy vấn độc lập. `census_date` chỉ được hỏi khi có số thật, mà khi
        # KHÔNG có số thật thì cả endpoint đã rơi về mock — nạp trước thừa đúng
        # một câu trong đúng cái trường hợp mà tốc độ không còn là vấn đề.
        nap_truoc(self.repo.bed_occupancy, self.repo.census_date)

        real = self.repo.bed_occupancy()
        nguon = "gold" if real else "mock"
        census = self.repo.census_date() if real else data.CENSUS_DATE
        depts = gold.with_bor(real or data.BOR_BY_DEPARTMENT)

        rows = [
            {**d,
             # Khoa kê giường tạm có thể occupied > beds → giường trống âm là vô
             # nghĩa, kẹp về 0 (bor_pct đã được with_bor kẹp trần 100%).
             "free": max(d["beds"] - d["occupied"], 0),
             "status": bor_row_status(d["bor_pct"])}
            for d in depts
        ]

        tong_giuong = sum(d["beds"] for d in depts)
        tong_dang_dung = sum(d["occupied"] for d in depts)

        if q:
            needle = q.lower()
            rows = [r for r in rows if needle in r["name"].lower()]
        if min_bor is not None:
            rows = [r for r in rows if r["bor_pct"] >= min_bor]
        rows.sort(key=SORTS.get(sort, SORTS["bor"]))

        return paginate(
            rows, page, page_size,
            bor_toan_vien=gold.bor_toan_vien(depts),
            tong_giuong=tong_giuong,
            tong_dang_dung=tong_dang_dung,
            census_date=census,
            nguon=nguon,
        )
