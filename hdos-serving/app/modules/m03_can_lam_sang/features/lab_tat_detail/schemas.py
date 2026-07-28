"""Contract /lab/tat-detail (riêng nghiệp vụ này)."""

from ...common.schemas import ApiModel


class TatCase(ApiModel):
    """Một ca đã trả kết quả, kèm TAT của chính ca đó."""

    # id_kq_xn — khoá DUY NHẤT của dòng. Một BN có nhiều ca nên `ma_benh_nhan`
    # không dùng làm rowKey được (bài học m02/inpatients).
    id: str
    ma_benh_nhan: str
    ten_benh_nhan: str
    ma_xn: str
    ten_xn: str
    ten_nhom_xn: str
    tat_phut: int
    # Ngưỡng của nhóm (dim_nhom_xn). NULL = nhóm chưa được chốt ngưỡng. Khi NULL
    # thì `chenh_lech`/`qua_chuan` cũng NULL: không có chuẩn thì không có "đạt hay
    # không đạt", đừng lấy 0 làm chuẩn.
    #
    # Từ 28/07/2026 cả 3 nhóm trong seed đều có ngưỡng, nhưng cột vẫn để nullable:
    # hợp đồng ingest khai `Int | None` nên nhóm mới bên gửi đẩy sang vẫn có thể
    # trống.
    tat_tieu_chuan_phut: int | None = None
    chenh_lech: int | None = None
    qua_chuan: bool | None = None
    # TRẠNG THÁI XN THẬT, lấy từ `dim_trang_thai_cls` (Đã chỉ định / Đã lấy mẫu /
    # Chưa thực hiện / Đang thực hiện / Trả kết quả, lọc `loai = 'XN'`). Trong bảng
    # này nó luôn là "Trả kết quả" vì tập ca đã bị giới hạn ở `t_tra_kq IS NOT NULL`
    # — hiện ra để đọc, KHÔNG làm bộ lọc (một lựa chọn thì lọc gì).
    ten_trang_thai: str
    # ĐÁNH GIÁ TAT so với ngưỡng nhóm: Quá chuẩn / Đạt chuẩn / Chưa có chuẩn. Do ta
    # TÍNH ra, không có trong danh mục nào — nên KHÔNG được gọi là "trạng thái".
    # Trước 28/07/2026 field này tên `trang_thai` và mạo danh danh mục của HIS.
    danh_gia_tat: str
    ngay_tra_kq: str | None = None
    t_lay_mau: str | None = None
    t_tra_kq: str | None = None


class TatDetailPage(ApiModel):
    """Envelope phân trang + phần tổng hợp của drawer."""

    items: list[TatCase]
    page: int
    page_size: int
    total: int
    total_pages: int

    # Hai số này PHẢI khớp card đã bấm ("44 phút", "18 ca · ngày 27/07"): cùng công
    # thức, cùng bộ ca. Tính lại theo cách khác là cách chắc chắn nhất để card và
    # drawer nói hai số khác nhau.
    tat_trung_binh: int | None = None
    so_ca: int = 0
    tat_tieu_chuan_phut: int | None = None
    # Số ca vượt ngưỡng chuẩn — lý do người ta mở drawer này ra.
    so_ca_qua_chuan: int = 0

    nhom: str | None = None          # nhóm XN đang lọc
    danh_gia_tat: str | None = None  # đánh giá TAT đang lọc
    ngay: str | None = None          # ngày trả kết quả đang xem
    ngay_bao_cao: str | None = None
    nhom_options: list[str] = []
    # Chỉ gồm giá trị CÓ THẬT trong tập đang xem (sau khi lọc nhóm của card), nên
    # mọi lựa chọn hiện ra đều chắc chắn còn dòng — cùng quy ước với
    # `/lab/pending-samples`.
    danh_gia_tat_options: list[str] = []
