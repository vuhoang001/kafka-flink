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
đó chính là con số trên card; người dùng tự chọn "Quá chuẩn" rồi thấy trung bình
đổi là đúng ý họ vừa hỏi ("mấy ca trễ đó trung bình bao lâu"), không phải sai lệch.
"""

import re
from decimal import ROUND_HALF_UP, Decimal

from .repository import TatDetailRepository

# Ngày là thứ DUY NHẤT phải nối vào SQL, nên chỉ nhận đúng YYYY-MM-DD rồi mới cho
# xuống repo. Các bộ lọc còn lại (nhóm) lọc trong Python.
NGAY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

PLACEHOLDER = "—"
TRANG_THAI_KHONG_RO = "Không rõ trạng thái"

# ĐÂY KHÔNG PHẢI "TRẠNG THÁI". Trạng thái XN là `dim_trang_thai_cls` (Đã chỉ định /
# Đã lấy mẫu / Chưa thực hiện / Đang thực hiện / Trả kết quả) và nó được trả riêng
# ở field `ten_trang_thai`. Ba giá trị dưới đây là ĐÁNH GIÁ TAT so với ngưỡng nhóm
# — một khái niệm khác hẳn, do ta tính chứ không có trong danh mục nào.
#
# Trước 28/07/2026 chúng bị đặt tên là `trang_thai` và hiện dưới cột "Trạng thái",
# tức là mạo danh danh mục của HIS. Đổi tên thành `danh_gia_tat` cho hết nhập nhằng.
#
# Vì sao vẫn giữ chúng làm bộ lọc: bảng này chỉ chứa ca đã trả kết quả
# (`t_tra_kq IS NOT NULL`), nên `ten_trang_thai` ở đây luôn là "Trả kết quả" cho
# 100% dòng — lọc theo nó không loại được dòng nào. Thứ thật sự thay đổi giữa các
# dòng là ca đó có vượt ngưỡng hay không.
DG_QUA_CHUAN = "Quá chuẩn"
DG_DAT_CHUAN = "Đạt chuẩn"
# Nhóm chưa chốt ngưỡng là trạng thái RIÊNG, không gộp vào "Đạt chuẩn": không có
# chuẩn thì không kết luận được là đạt.
#
# Từ 28/07/2026 cả 3 nhóm trong seed đều đã có ngưỡng (Vi sinh 2880′) nên nhánh
# này KHÔNG còn dòng nào chạy vào với dữ liệu demo. GIỮ NGUYÊN, đừng dọn: ngưỡng
# là cột `Int | None` bên hợp đồng ingest, bên gửi hoàn toàn có thể đẩy null cho
# một nhóm mới. Bỏ nhánh này thì lúc đó `qua_chuan` sẽ so với None và mọi ca của
# nhóm đó thành "quá chuẩn" — sai im lặng, không có lỗi nào báo.
DG_CHUA_CO_CHUAN = "Chưa có chuẩn"

# Thứ tự cố định để dropdown không nhảy lung tung giữa các ngày; nặng nhất lên đầu.
DG_THU_TU = (DG_QUA_CHUAN, DG_DAT_CHUAN, DG_CHUA_CO_CHUAN)


class TatDetailService:
    def __init__(self, repo: TatDetailRepository):
        self.repo = repo

    def tat_detail(
        self,
        nhom: str | None = None,
        danh_gia_tat: str | None = None,
        ngay: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict:
        ngay_bao_cao = self.repo.ngay_bao_cao("fact_ket_qua_xn")
        ngay_xem = (ngay or "").strip()[:10]
        if ngay_xem and not NGAY_RE.match(ngay_xem):
            ngay_xem = ""

        rows = self.repo.tat_tung_ca(ngay_xem or None)
        if rows is None:
            # Không đọc được kho — envelope rỗng, KHÔNG giả vờ "không có ca nào".
            return self._page([], page, page_size, ngay_xem or ngay_bao_cao,
                              ngay_bao_cao, nhom, danh_gia_tat, [], [])

        rows = [self._row(r) for r in rows]
        # Ngày thực sự đang xem: repo đã tự dùng ngày báo cáo khi không truyền, nên
        # lấy lại từ chính dòng trả về để FE hiện đúng trên DatePicker.
        ngay_hien = ngay_xem or (rows[0]["ngay_tra_kq"] if rows else ngay_bao_cao)

        # Danh mục nhóm lấy từ chính tập của ngày đó ⇒ không có lựa chọn chết.
        nhom_options = sorted({r["ten_nhom_xn"] for r in rows})

        if nhom:
            want = nhom.strip().lower()
            rows = [r for r in rows if r["ten_nhom_xn"].lower() == want]

        # SAU khi lọc nhóm: drawer luôn mở kèm nhóm của card, nên danh mục đánh giá
        # phải nói về đúng tập đang xem. Lấy trước khi lọc đánh giá thì người dùng
        # mới đổi qua lại được giữa các lựa chọn.
        danh_gia_options = [t for t in DG_THU_TU
                            if any(r["danh_gia_tat"] == t for r in rows)]

        if danh_gia_tat:
            want = danh_gia_tat.strip().lower()
            rows = [r for r in rows if r["danh_gia_tat"].lower() == want]

        return self._page(rows, page, page_size, ngay_hien, ngay_bao_cao,
                          nhom, danh_gia_tat, nhom_options, danh_gia_options)

    @staticmethod
    def _row(r: dict) -> dict:
        tat = r["tat_phut"]
        chuan = r.get("tat_tieu_chuan_phut")
        qua_chuan = None if chuan is None else tat > chuan
        return {
            "danh_gia_tat": (DG_CHUA_CO_CHUAN if qua_chuan is None
                             else DG_QUA_CHUAN if qua_chuan else DG_DAT_CHUAN),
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
            "ngay_tra_kq": r.get("ngay_tra_kq"),
            "t_lay_mau": r.get("t_lay_mau"),
            "t_tra_kq": r.get("t_tra_kq"),
        }

    @classmethod
    def _page(cls, rows, page, page_size, ngay, ngay_bao_cao,
              nhom, danh_gia_tat, nhom_options, danh_gia_options) -> dict:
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
            "danh_gia_tat": danh_gia_tat,
            "ngay": ngay,
            "ngay_bao_cao": ngay_bao_cao,
            "nhom_options": nhom_options,
            "danh_gia_tat_options": danh_gia_options,
        }

    @staticmethod
    def _tb(values: list[int]) -> int | None:
        """Trung bình, làm tròn NỬA LÊN cho khớp `round()` của Trino."""
        if not values:
            return None
        tb = Decimal(sum(values)) / Decimal(len(values))
        return int(tb.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
