"""Business logic /lab/pending-samples — drill-down card "Mẫu đang xử lý".

Cột theo spec M03: Thời gian thực hiện · Tên bệnh nhân · Nhóm xét nghiệm · Mã XN ·
Tên XN · Trạng thái XN. Bộ lọc: theo ngày · trạng thái XN · nhóm XN.

API MẶC ĐỊNH KHÔNG LỌC NGÀY — không truyền `ngay` là trả tồn của MỌI ngày. Đây là
quy ước của HỢP ĐỒNG và phải giữ: nó chính là đường để giao diện quay về toàn cảnh
khi người dùng xoá bộ lọc ngày.

⚠️ ĐỪNG NHẦM VỚI MẶC ĐỊNH CỦA GIAO DIỆN. Từ 04/08/2026, drawer bên front-end MỞ RA
LÀ ĐÃ LỌC SẴN NGÀY HÔM NAY — nó đọc `ngay_bao_cao` trong phản hồi đầu tiên rồi gọi
lại kèm ngày đó (theo yêu cầu: bấm vào một thẻ ghi rõ "ngày 04/08" mà rơi vào bảng
trộn nhiều ngày thì rất khó đọc). Ba mốc, đừng lẫn:

    THẺ           = mẫu CỦA NGÀY HÔM NAY còn đang xử lý (xem `lab_kpis/repository`)
    API mặc định  = TOÀN BỘ hàng tồn, mọi ngày
    DRAWER mở ra  = lọc sẵn KHOẢNG hôm nay–hôm nay; xoá lọc thì về toàn bộ

ĐỪNG đẩy mặc định "hôm nay" xuống backend cho gọn: làm vậy thì "xoá lọc" lại tự lọc
về hôm nay, người dùng bị nhốt trong đúng một ngày và mất đường nhìn thấy mẫu lấy
từ hôm trước chưa trả kết quả — đúng nhóm ca CHẬM NHẤT.

`tong_dang_xu_ly` (mọi ngày) luôn hiện cạnh `tong_trong_ky` trên drawer, nên việc
lọc sẵn hôm nay KHÔNG giấu mất hàng tồn cũ: hai số lệch nhau là thấy ngay còn tồn.

`tong_dang_xu_ly` cố tình tính TRƯỚC mọi bộ lọc để luôn là con số tổng tồn —
cùng quy ước với các drawer m02.

Lọc chạy trong Python chứ không nối vào SQL: input là chuỗi người dùng chọn, và tập
hàng chờ vốn nhỏ (mẫu trả kết quả rơi khỏi tập ngay) nên không đáng đánh đổi.
"""

from functools import partial

from app.shared.song_song import nap_truoc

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
        tu_ngay: str | None = None,
        den_ngay: str | None = None,
        nhom: str | None = None,
        trang_thai: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict:
        # Hai truy vấn độc lập, cả hai đều chạy → nạp trước song song.
        nap_truoc(
            self.repo.dang_xu_ly_chi_tiet,
            partial(self.repo.ngay_bao_cao, "fact_ket_qua_xn"),
        )

        rows = self.repo.dang_xu_ly_chi_tiet()
        ngay_bao_cao = self.repo.ngay_bao_cao("fact_ket_qua_xn")

        if rows is None:
            # Không đọc được kho — trả envelope rỗng chứ không giả vờ "không có mẫu".
            return self._page([], 0, 0, page, page_size, None, None, ngay_bao_cao, [], [], [])

        rows = [self._row(r) for r in rows]
        tong = len(rows)

        # Khoảng ngày đang xem: CHỈ khi người dùng tự chọn. Không chọn = mọi ngày.
        #
        # HAI ĐẦU LỌC ĐỘC LẬP, và dòng THIẾU `ngay_chi_dinh` bị loại khi có BẤT KỲ
        # đầu nào — không để nó lọt `<= den_ngay` nhưng bị chặn bởi `>= tu_ngay`, vì
        # như thế cùng một dòng lúc ẩn lúc hiện tuỳ người dùng kéo đầu nào của
        # RangePicker (bẫy đã ghi ở `m02/features/inpatients/service.py`).
        #
        # So CHUỖI được vì `ngay_chi_dinh` đã là 'YYYY-MM-DD' (repo cắt sẵn từ
        # timestamp ISO): với ISO thì so chuỗi đúng bằng so ngày. KHÁC hẳn
        # `dashboard/revenue_daily` vốn khoá theo `date_key` số YYYYMMDD và đã vấp
        # đúng chỗ này — ở đây không có chuyện đó, nhưng đừng đổi nguồn cột mà quên.
        tu = (tu_ngay or "").strip()[:10] or None
        den = (den_ngay or "").strip()[:10] or None
        trong_ky = rows
        if tu:
            trong_ky = [r for r in trong_ky if r["ngay_chi_dinh"] and r["ngay_chi_dinh"] >= tu]
        if den:
            trong_ky = [r for r in trong_ky if r["ngay_chi_dinh"] and r["ngay_chi_dinh"] <= den]

        # Danh mục dropdown lấy từ tập ĐANG XEM, trước khi lọc nhóm/trạng thái —
        # nhờ vậy mọi lựa chọn hiện ra đều chắc chắn còn dòng để xem.
        nhom_options = sorted({r["ten_nhom_xn"] for r in trong_ky})
        trang_thai_options = sorted({r["ten_trang_thai"] for r in trong_ky})
        # Danh sách ngày CÓ mẫu tồn — để DatePicker không cho chọn ngày rỗng.
        ngay_options = sorted({r["ngay_chi_dinh"] for r in rows if r["ngay_chi_dinh"]},
                              reverse=True)

        ket_qua = trong_ky
        if nhom:
            want = nhom.strip().lower()
            ket_qua = [r for r in ket_qua if r["ten_nhom_xn"].lower() == want]
        if trang_thai:
            want = trang_thai.strip().lower()
            ket_qua = [r for r in ket_qua if r["ten_trang_thai"].lower() == want]

        return self._page(
            ket_qua, tong, len(trong_ky), page, page_size,
            tu, den, ngay_bao_cao, nhom_options, trang_thai_options, ngay_options,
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
    def _page(rows, tong, trong_ky, page, page_size,
              tu_ngay, den_ngay, ngay_bao_cao, nhom_options, trang_thai_options,
              ngay_options=()) -> dict:
        total = len(rows)
        start = (page - 1) * page_size
        return {
            "items": rows[start:start + page_size],
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": (total + page_size - 1) // page_size if total else 0,
            "tong_dang_xu_ly": tong,
            "tong_trong_ky": trong_ky,
            "tu_ngay": tu_ngay,
            "den_ngay": den_ngay,
            "ngay_bao_cao": ngay_bao_cao,
            "nhom_options": nhom_options,
            "trang_thai_options": trang_thai_options,
            "ngay_options": list(ngay_options),
        }
