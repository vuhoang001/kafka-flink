"""Business logic /lab/tat-detail — drill-down 2 card "TAT Huyết học/Sinh hóa TB".

Card cho con số TRUNG BÌNH; bảng này cho biết trung bình đó do những ca nào tạo ra,
ca chậm nhất lên đầu. Đó là toàn bộ mục đích: trung bình 44 phút không phân biệt
được "cả ngày đều 44 phút" với "17 ca 20 phút + 1 ca 8 tiếng", mà hai tình huống
đó đòi hai cách xử lý khác hẳn nhau.

`tat_trung_binh` phải bằng ĐÚNG con số trên card. Card tính bằng
`round(avg(date_diff('minute', t_lay_mau, t_tra_kq)))` trong Trino, nên ở đây làm
tròn NỬA LÊN cho khớp — `round()` của Python làm tròn về số chẵn (banker's
rounding): 44.5 ra 44 trong khi Trino ra 45.

Mặc định ngày = ngày báo cáo, cùng lý do đã ghi ở /lab/pending-samples: ingest nạp
theo lô nên hôm nay có thể chưa có dòng nào.

Phần tổng hợp (`tat_trung_binh` / `so_ca` / `so_ca_qua_chuan`) tính SAU mọi bộ lọc,
tức nó luôn mô tả đúng tập đang hiện trong bảng. Lúc mới mở drawer chưa lọc gì thì
đó chính là con số trên card.
"""

import re
from decimal import ROUND_HALF_UP, Decimal
from functools import partial

from app.shared.song_song import nap_truoc

from .repository import TatDetailRepository

# Ngày là thứ DUY NHẤT phải nối vào SQL, nên chỉ nhận đúng YYYY-MM-DD rồi mới cho
# xuống repo. Các bộ lọc còn lại (nhóm) lọc trong Python.
NGAY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

PLACEHOLDER = "—"
TRANG_THAI_KHONG_RO = "Không rõ trạng thái"

# BỘ LỌC LÀ TRẠNG THÁI XN THẬT (`dim_trang_thai_cls`, `loai = 'XN'`), theo yêu cầu
# ngày 28/07/2026.
#
# BIẾT TRƯỚC VÀ CHẤP NHẬN: bảng này chỉ chứa ca đã trả kết quả (`da_xay_ra(t_tra_kq)`)
# nên `ten_trang_thai` là "Trả kết quả" cho 100% dòng — kiểm trên seed 1733/1733.
# Dropdown vì thế chỉ có một lựa chọn và không loại được dòng nào. Đây KHÔNG phải lỗi
# cấu hình, đừng "sửa" bằng cách nới điều kiện WHERE để có thêm trạng thái: bỏ điều
# kiện đó thì ca chưa trả kết quả lọt vào và TAT của chúng không tính được, con số
# trung bình sẽ lệch hẳn con số trên card.
#
# Bộ lọc theo trạng thái CÓ tác dụng thật ở `/lab/pending-samples` (Đã lấy mẫu /
# Đang thực hiện) — đó mới là drawer mà spec M03 gắn bộ lọc trạng thái vào.
#
# ĐÃ BỎ bộ lọc "Đánh giá TAT" (Quá chuẩn / Đạt chuẩn / Chưa có chuẩn) cùng ngày
# theo yêu cầu. Phần đánh giá vẫn còn ở chỗ khác của drawer: `qua_chuan` /
# `chenh_lech` từng dòng và `so_ca_qua_chuan` ở phần tổng hợp.


class TatDetailService:
    def __init__(self, repo: TatDetailRepository):
        self.repo = repo

    def tat_detail(
        self,
        nhom: str | None = None,
        trang_thai: str | None = None,
        ngay: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict:
        # `ngay_xem` chỉ dựa vào tham số URL nên tính được TRƯỚC khi hỏi Trino —
        # nhờ vậy hai truy vấn vốn không liên quan gì nhau chạy được cùng lượt
        # thay vì nối đuôi.
        ngay_xem = (ngay or "").strip()[:10]
        if ngay_xem and not NGAY_RE.match(ngay_xem):
            ngay_xem = ""
        nap_truoc(
            partial(self.repo.ngay_bao_cao, "fact_ket_qua_xn"),
            partial(self.repo.tat_tung_ca, ngay_xem or None),
        )

        ngay_bao_cao = self.repo.ngay_bao_cao("fact_ket_qua_xn")

        rows = self.repo.tat_tung_ca(ngay_xem or None)
        if rows is None:
            # Không đọc được kho — envelope rỗng, KHÔNG giả vờ "không có ca nào".
            return self._page([], page, page_size, ngay_xem or ngay_bao_cao,
                              ngay_bao_cao, nhom, trang_thai, [], [])

        rows = [self._row(r) for r in rows]
        # Ngày thực sự đang xem: repo đã tự dùng ngày báo cáo khi không truyền, nên
        # lấy lại từ chính dòng trả về để FE hiện đúng trên DatePicker.
        #
        # LẤY `ngay_chi_dinh`, KHÔNG LẤY `ngay_tra_kq`: cột neo của cả card lẫn
        # drawer là ngày CHỈ ĐỊNH, mà bảng thì sắp ca CHẬM NHẤT lên đầu — với Vi
        # sinh (ủ tới 48 giờ) ngày trả kết quả của dòng đầu thường là hôm sau, nên
        # đọc nó thì DatePicker nhảy sang một ngày không ai chọn.
        ngay_hien = ngay_xem or (rows[0]["ngay_chi_dinh"] if rows else ngay_bao_cao)

        # Danh mục nhóm lấy từ chính tập của ngày đó ⇒ không có lựa chọn chết.
        nhom_options = sorted({r["ten_nhom_xn"] for r in rows})

        if nhom:
            want = nhom.strip().lower()
            rows = [r for r in rows if r["ten_nhom_xn"].lower() == want]

        # SAU khi lọc nhóm: drawer luôn mở kèm nhóm của card, nên danh mục trạng
        # thái phải nói về đúng tập đang xem. Lấy trước khi lọc trạng thái thì
        # người dùng mới đổi qua lại được giữa các lựa chọn.
        trang_thai_options = sorted({r["ten_trang_thai"] for r in rows})

        if trang_thai:
            want = trang_thai.strip().lower()
            rows = [r for r in rows if r["ten_trang_thai"].lower() == want]

        return self._page(rows, page, page_size, ngay_hien, ngay_bao_cao,
                          nhom, trang_thai, nhom_options, trang_thai_options)

    @staticmethod
    def _row(r: dict) -> dict:
        tat = r["tat_phut"]
        chuan = r.get("tat_tieu_chuan_phut")
        qua_chuan = None if chuan is None else tat > chuan
        return {
            # Trạng thái XN THẬT theo `dim_trang_thai_cls`. NULL nghĩa là mã trạng
            # thái của dòng không tra được trong danh mục — nói thẳng ra chứ đừng
            # đoán "Trả kết quả", vì dòng như vậy CHÍNH LÀ dấu hiệu danh mục thiếu.
            "ten_trang_thai": r.get("ten_trang_thai") or TRANG_THAI_KHONG_RO,
            "id": r["id"],
            "ma_benh_nhan": r["ma_benh_nhan"],
            "ten_benh_nhan": r["ten_benh_nhan"] or r["ma_benh_nhan"],
            "ma_xn": r["ma_xn"] or PLACEHOLDER,
            "ten_xn": r.get("ten_xn") or PLACEHOLDER,
            "ten_nhom_xn": r["ten_nhom_xn"],
            "tat_phut": tat,
            "tat_tieu_chuan_phut": chuan,
            # Nhóm chưa chốt ngưỡng thì KHÔNG có "đạt/không đạt". Để None chứ đừng
            # lấy 0 làm chuẩn — mọi ca sẽ thành "quá chuẩn".
            "chenh_lech": None if chuan is None else tat - chuan,
            "qua_chuan": qua_chuan,
            "ngay_chi_dinh": r.get("ngay_chi_dinh"),
            "ngay_tra_kq": r.get("ngay_tra_kq"),
            "t_lay_mau": r.get("t_lay_mau"),
            "t_tra_kq": r.get("t_tra_kq"),
        }

    @classmethod
    def _page(cls, rows, page, page_size, ngay, ngay_bao_cao,
              nhom, trang_thai, nhom_options, trang_thai_options) -> dict:
        total = len(rows)
        start = (page - 1) * page_size
        return {
            "items": rows[start:start + page_size],
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": (total + page_size - 1) // page_size if total else 0,
            "tat_trung_binh": cls._tb([r["tat_phut"] for r in rows]),
            "so_ca": total,
            # Ngưỡng của nhóm đang xem; None khi lọc nhiều nhóm mà chưa nhóm nào có
            # ngưỡng, hoặc khi bảng rỗng.
            "tat_tieu_chuan_phut": next(
                (r["tat_tieu_chuan_phut"] for r in rows
                 if r["tat_tieu_chuan_phut"] is not None), None),
            "so_ca_qua_chuan": sum(1 for r in rows if r["qua_chuan"]),
            "nhom": nhom,
            "trang_thai": trang_thai,
            "ngay": ngay,
            "ngay_bao_cao": ngay_bao_cao,
            "nhom_options": nhom_options,
            "trang_thai_options": trang_thai_options,
        }

    @staticmethod
    def _tb(values: list[int]) -> int | None:
        """Trung bình, làm tròn NỬA LÊN cho khớp `round()` của Trino."""
        if not values:
            return None
        tb = Decimal(sum(values)) / Decimal(len(values))
        return int(tb.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
