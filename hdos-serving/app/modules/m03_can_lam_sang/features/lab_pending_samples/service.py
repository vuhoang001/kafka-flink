"""Business logic /lab/pending-samples — drill-down card "Mẫu đang xử lý".

Theo spec M03, click vào card sẽ ra danh sách chi tiết mẫu đang xử lý TRONG NGÀY,
gồm: Thời gian thực hiện · Tên bệnh nhân · Nhóm xét nghiệm · Mã XN · Tên XN ·
Trạng thái XN. Bộ lọc: theo ngày (mặc định ngày hiện tại) · trạng thái XN · nhóm XN.

MẶC ĐỊNH NGÀY = NGÀY BÁO CÁO, KHÔNG PHẢI `current_date`. Spec viết cho HIS bắn
realtime; luồng ingest của ta nạp theo lô nên hôm nay có thể chưa có dòng nào, và
mặc định cứng vào hôm nay sẽ ra drawer rỗng trong khi card vẫn hiện số > 0 — người
dùng không có cách nào đoán ra là do chưa nạp. Ngày báo cáo = ngày chỉ định mới
nhất có dữ liệu; khi ingest chạy đều thì nó CHÍNH LÀ hôm nay và khớp spec.

`tong_dang_xu_ly` cố tình tính TRƯỚC mọi bộ lọc để luôn khớp card KPI mà người dùng
vừa bấm vào — cùng quy ước với các drawer m02.

Lọc chạy trong Python chứ không nối vào SQL: input là chuỗi người dùng chọn, và tập
hàng chờ vốn nhỏ (mẫu trả kết quả rơi khỏi tập ngay) nên không đáng đánh đổi.
"""

from .repository import PendingSamplesRepository

PLACEHOLDER = "—"
# Mẫu có mã XN ngoài danh mục vẫn phải hiện; gom vào nhóm này thay vì bị JOIN loại.
NHOM_KHAC = "Khác"
TRANG_THAI_KHONG_RO = "Không rõ trạng thái"


class PendingSamplesService:
    def __init__(self, repo: PendingSamplesRepository):
        self.repo = repo

    def pending_samples(
        self,
        ngay: str | None = None,
        nhom: str | None = None,
        trang_thai: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict:
        rows = self.repo.dang_xu_ly_chi_tiet()
        ngay_bao_cao = self.repo.ngay_bao_cao("fact_ket_qua_xn")

        if rows is None:
            # Không đọc được kho — trả envelope rỗng chứ không giả vờ "không có mẫu".
            return self._page([], 0, 0, page, page_size, None, ngay_bao_cao, [], [])

        rows = [self._row(r) for r in rows]
        tong = len(rows)

        # Ngày đang xem: người dùng chọn, không chọn thì lấy ngày báo cáo.
        ngay_xem = (ngay or "").strip()[:10] or ngay_bao_cao
        trong_ngay = [r for r in rows if r["ngay_chi_dinh"] == ngay_xem] if ngay_xem else rows

        # Danh mục dropdown lấy từ tập CỦA NGÀY ĐÓ, trước khi lọc nhóm/trạng thái —
        # nhờ vậy mọi lựa chọn hiện ra đều chắc chắn còn dòng để xem.
        nhom_options = sorted({r["ten_nhom_xn"] for r in trong_ngay})
        trang_thai_options = sorted({r["ten_trang_thai"] for r in trong_ngay})

        ket_qua = trong_ngay
        if nhom:
            want = nhom.strip().lower()
            ket_qua = [r for r in ket_qua if r["ten_nhom_xn"].lower() == want]
        if trang_thai:
            want = trang_thai.strip().lower()
            ket_qua = [r for r in ket_qua if r["ten_trang_thai"].lower() == want]

        return self._page(
            ket_qua, tong, len(trong_ngay), page, page_size,
            ngay_xem, ngay_bao_cao, nhom_options, trang_thai_options,
        )

    @staticmethod
    def _row(r: dict) -> dict:
        """Chuẩn hoá dòng repo. NULL của danh mục thành nhãn nói rõ là 'không tra được',
        chứ không đoán bừa một giá trị hợp lý — dòng như vậy chính là dấu hiệu danh
        mục đang thiếu, đừng che nó đi."""
        return {
            "id": r["id"],
            "ma_benh_nhan": r["ma_benh_nhan"],
            "ten_benh_nhan": r["ten_benh_nhan"] or r["ma_benh_nhan"],
            "ma_xn": r["ma_xn"] or PLACEHOLDER,
            "ten_xn": r.get("ten_xn") or PLACEHOLDER,
            "ten_nhom_xn": r.get("ten_nhom_xn") or NHOM_KHAC,
            "ten_trang_thai": r.get("ten_trang_thai") or TRANG_THAI_KHONG_RO,
            "ngay_chi_dinh": r.get("ngay_chi_dinh"),
            "t_chi_dinh": r.get("t_chi_dinh"),
            "t_lay_mau": r.get("t_lay_mau"),
            "t_thuc_hien": r.get("t_thuc_hien"),
        }

    @staticmethod
    def _page(rows, tong, trong_ngay, page, page_size,
              ngay, ngay_bao_cao, nhom_options, trang_thai_options) -> dict:
        total = len(rows)
        start = (page - 1) * page_size
        return {
            "items": rows[start:start + page_size],
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": (total + page_size - 1) // page_size if total else 0,
            "tong_dang_xu_ly": tong,
            "tong_trong_ngay": trong_ngay,
            "ngay": ngay,
            "ngay_bao_cao": ngay_bao_cao,
            "nhom_options": nhom_options,
            "trang_thai_options": trang_thai_options,
        }
