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

    # Tổng mẫu đang xử lý KHÔNG lọc gì — bằng đúng con số card KPI "Mẫu đang xử lý".
    # Giữ ngoài bộ lọc có chủ ý: người dùng mở drawer TỪ card đó, nên phần tổng phải
    # luôn khớp card dù đang lọc ngày/nhóm/trạng thái nào.
    tong_dang_xu_ly: int
    # Số mẫu đang xử lý của riêng NGÀY đang xem (trước khi lọc nhóm/trạng thái).
    tong_trong_ngay: int

    ngay: str | None = None          # ngày đang lọc (YYYY-MM-DD)
    ngay_bao_cao: str | None = None  # ngày mặc định = ngày có dữ liệu mới nhất

    # Danh mục dựng dropdown, lấy từ CHÍNH tập đang xử lý của ngày đó — không phải
    # từ bảng dim. Lấy từ dim sẽ đẻ ra lựa chọn chết: "Trả kết quả" không bao giờ
    # xuất hiện ở đây (mẫu trả kết quả rơi khỏi tập), chọn vào là ra 0 dòng mà
    # không hiểu vì sao. Đúng bài học của dropdown Khoa ở m02.
    nhom_options: list[str] = []
    trang_thai_options: list[str] = []
