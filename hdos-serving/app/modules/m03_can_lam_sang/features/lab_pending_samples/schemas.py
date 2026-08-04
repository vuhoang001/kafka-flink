"""Contract /lab/pending-samples (riêng nghiệp vụ này)."""

from ...common.schemas import ApiModel


class PendingSample(ApiModel):
    """Một mẫu đã lấy nhưng chưa trả kết quả."""

    # Khoá DUY NHẤT của dòng (id_kq_xn) — rowKey phía FE. Một bệnh nhân có nhiều
    # mẫu nên `ma_benh_nhan` KHÔNG dùng làm khoá được (đã vấp ở m02/inpatients).
    id: str
    ma_benh_nhan: str
    ten_benh_nhan: str
    ma_xn: str
    ten_xn: str
    ten_nhom_xn: str
    ten_trang_thai: str
    ngay_chi_dinh: str | None = None     # YYYY-MM-DD
    t_chi_dinh: str | None = None        # ISO datetime
    t_lay_mau: str | None = None         # ISO datetime
    # NULL = mẫu chưa vào máy. FE hiện "—", KHÔNG suy ra thời điểm khác.
    t_thuc_hien: str | None = None


class PendingSamplesPage(ApiModel):
    """Envelope phân trang + phần tổng hợp của drawer."""

    items: list[PendingSample]
    page: int
    page_size: int
    total: int
    total_pages: int

    # TỔNG TỒN MỌI NGÀY, không lọc gì — con số chính của drawer từ 31/07/2026.
    # Giữ ngoài bộ lọc có chủ ý: đây là câu trả lời cho "kho còn bao nhiêu mẫu
    # chưa trả kết quả", phải đứng yên dù người dùng đang lọc ngày/nhóm/trạng thái.
    #
    # ⚠️ KHÔNG còn bằng con số trên card KPI. Card nay chỉ đếm mẫu CỦA NGÀY HÔM NAY
    # (xem `lab_kpis/repository.mau_dang_xu_ly`), nên `tong_dang_xu_ly` >= card —
    # phần chênh chính là mẫu tồn từ các ngày trước. Đó là chủ ý, đừng "sửa cho khớp".
    tong_dang_xu_ly: int
    # Số mẫu trong KHOẢNG ngày đang lọc (trước khi lọc nhóm/trạng thái). Không lọc
    # ngày thì bằng `tong_dang_xu_ly`.
    #
    # Tên là "trong kỳ" chứ không phải "trong ngày" từ 04/08/2026: bộ lọc nay là một
    # KHOẢNG, và giữ tên cũ thì con số 3 ngày lại nằm dưới nhãn "trong ngày".
    tong_trong_ky: int

    # Khoảng ngày đang lọc. Cả hai None = đang xem MỌI ngày. Hai đầu độc lập: chỉ có
    # `tu_ngay` nghĩa là "từ ngày đó tới nay", chỉ có `den_ngay` là "tất cả tới ngày đó".
    tu_ngay: str | None = None
    den_ngay: str | None = None
    ngay_bao_cao: str | None = None  # "hôm nay" theo mốc của module — nhãn tham chiếu
    # Các ngày CÓ mẫu tồn, mới nhất trước. Dựng bộ chọn ngày từ đây để người dùng
    # không chọn phải ngày chắc chắn rỗng — cùng lập luận với `nhom_options`.
    ngay_options: list[str] = []

    # Danh mục dựng dropdown, lấy từ CHÍNH tập đang xử lý của ngày đó — không phải
    # từ bảng dim. Lấy từ dim sẽ đẻ ra lựa chọn chết: "Trả kết quả" không bao giờ
    # xuất hiện ở đây (mẫu trả kết quả rơi khỏi tập), chọn vào là ra 0 dòng mà
    # không hiểu vì sao. Đúng bài học của dropdown Khoa ở m02.
    nhom_options: list[str] = []
    trang_thai_options: list[str] = []
