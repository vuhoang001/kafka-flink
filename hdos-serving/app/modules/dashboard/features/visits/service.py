"""Business logic /visits — làm sạch input, gọi repo, đóng envelope + tổng hợp.

TỔNG HỢP TÍNH TRÊN TOÀN NGÀY, KHÔNG THEO FILTER. Người dùng mở drawer từ tile
"Lượt khám hôm nay: 46" nên `tong_luot` phải là 46, kể cả khi họ đang lọc khoa và
bảng chỉ còn một dòng. Số đó lấy từ `luot_kham()` của base — ĐÚNG câu mà card KPI
dùng, nên tile và drawer không thể lệch.

`page_size` bị chặn trần ở router (le=100). Input chuỗi đi qua `gold.safe_str`
(escape nháy đơn) và `gold.safe_date` (chỉ nhận YYYY-MM-DD, sai thì 400) — không
có chuỗi thô nào của người dùng chạm vào SQL.
"""

from app.shared import gold
from app.shared.song_song import nap_truoc

from ...common.pagination import envelope
from .repository import SORTS, VisitsRepository


class VisitsService:
    def __init__(self, repo: VisitsRepository):
        self.repo = repo

    def visits(self, page, page_size, sort, ngay, q, trang_thai_kham,
               trang_thai_xn, khoa, cap_cuu, thanh_toan) -> dict:
        ngay_ok = gold.safe_date(ngay, "ngay") if ngay else None
        # Gom tham số ra biến để lượt nạp trước và lượt gọi thật dùng CHUNG một bộ
        # — lệch một tham số là lệch khoá cache, nạp trước thành vô ích trong im lặng.
        loc = dict(
            offset=(page - 1) * page_size,
            limit=page_size,
            sort=sort if sort in SORTS else "moi_nhat",
            ngay=ngay_ok,
            q=gold.safe_str(q) if q else None,
            trang_thai_kham=trang_thai_kham,
            trang_thai_xn=trang_thai_xn,
            khoa=gold.safe_str(khoa) if khoa else None,
            cap_cuu=cap_cuu,
            thanh_toan=thanh_toan,
        )
        # Hai truy vấn độc lập (danh sách · card lượt khám hôm nay/hôm qua).
        nap_truoc(lambda: self.repo.visits(**loc), self.repo.luot_kham)

        items, total = self.repo.visits(**loc)

        # Nền so sánh của tile: hôm nay vs CÙNG GIỜ hôm qua. Chỉ có ý nghĩa cho
        # "hôm nay" — xem ngày khác thì không có mốc "cùng giờ" nào để so.
        tong = tong_hq = 0
        ty_le = None
        row = self.repo.luot_kham()
        if row:
            tong = int(row["hom_nay"] or 0)
            tong_hq = int(row["hom_qua"] or 0)
            if tong_hq:
                ty_le = round((tong - tong_hq) / tong_hq * 100, 1)
        if ngay_ok:
            # Lọc sang ngày khác: `tong_luot` của hôm nay không còn là tổng của tập
            # đang xem. Lấy chính `total` (chưa phân trang) làm tổng, và bỏ phần so
            # sánh — hiện % tăng của hôm nay bên cạnh dữ liệu ngày khác là nói dối.
            tong, tong_hq, ty_le = total, 0, None

        return envelope(
            items, total, page, page_size,
            tong_luot=tong,
            tong_luot_hom_qua=tong_hq,
            ty_le_tang_pct=ty_le,
            ngay=ngay_ok,
            nguon="silver",
        )
