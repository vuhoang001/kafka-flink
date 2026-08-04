"""Business logic /inpatients — làm sạch input, đóng envelope + tổng hợp.

Tổng hợp lấy từ ĐÚNG hai truy vấn nền mà card KPI dùng (`noi_tru()` và
`bed_occupancy()` của base), nên `tong_noi_tru` luôn bằng con số trên tile "BN nội
trú" và `giuong_dang_dung` luôn bằng tổng của biểu đồ công suất giường — kể cả khi
người dùng đang lọc bảng còn một dòng.

`chua_co_giuong` = tổng nội trú − giường đang dùng. Con số này là LỜI GIẢI THÍCH cho
câu hỏi "sao BN nội trú lại nhiều hơn giường đang dùng": đó là số bệnh nhân đã nhập
viện mà chưa được gán giường (hoặc đang giữa hai giường khi chuyển khoa). Kẹp sàn 0
vì về mặt dữ liệu nó không thể âm — âm nghĩa là có giường mở mà không có đợt nào,
tình huống `diag_giuong` kiểm là 0.
"""

from app.shared import gold
from app.shared.song_song import nap_truoc

from ...common.pagination import envelope
from .repository import SORTS, InpatientsRepository


class InpatientsService:
    def __init__(self, repo: InpatientsRepository):
        self.repo = repo

    def inpatients(self, page, page_size, sort, q, khoa, nguy_kich,
                   nhap_hom_nay, tu_ngay, den_ngay, co_giuong, bac_si=None) -> dict:
        # Gom tham số ra biến để dùng được cả ở lượt nạp trước lẫn lượt gọi thật —
        # viết lại nguyên khối kwargs hai lần là cách chắc chắn nhất để mai kia
        # sửa một bên quên bên kia, và khi đó nạp trước sẽ hâm nóng SAI câu SQL
        # (khác tham số = khác khoá cache) mà không ai nhận ra, chỉ thấy chậm.
        loc = dict(
            offset=(page - 1) * page_size,
            limit=page_size,
            sort=sort if sort in SORTS else "nguy_kich",
            q=gold.safe_str(q) if q else None,
            khoa=gold.safe_str(khoa) if khoa else None,
            nguy_kich=nguy_kich,
            nhap_hom_nay=nhap_hom_nay,
            tu_ngay=gold.safe_date(tu_ngay, "tu_ngay") if tu_ngay else None,
            den_ngay=gold.safe_date(den_ngay, "den_ngay") if den_ngay else None,
            co_giuong=co_giuong,
            bac_si=gold.safe_str(bac_si) if bac_si else None,
        )
        # 3 truy vấn độc lập (danh sách · card nội trú · công suất giường) → song song.
        nap_truoc(
            lambda: self.repo.inpatients(**loc),
            self.repo.noi_tru,
            self.repo.bed_occupancy,
        )

        items, total = self.repo.inpatients(**loc)

        row = self.repo.noi_tru()
        tong = int(row["dang_nam"] or 0) if row else 0
        nhap = int(row["nhap_hom_nay"] or 0) if row else 0

        depts = self.repo.bed_occupancy()
        tong_giuong = sum(int(d.get("beds") or 0) for d in depts)
        dang_dung = sum(int(d.get("occupied") or 0) for d in depts)

        return envelope(
            items, total, page, page_size,
            tong_noi_tru=tong,
            nhap_vien_hom_nay=nhap,
            tong_giuong=tong_giuong,
            giuong_dang_dung=dang_dung,
            chua_co_giuong=max(tong - dang_dung, 0),
            nguon="silver",
        )
