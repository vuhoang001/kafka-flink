"""Contract /radiology/orders-detail (riêng nghiệp vụ này)."""

from ...common.schemas import ApiModel

# Ba loại drill-down, mỗi loại ứng với một card CĐHA. Giá trị là thứ FE gửi lên
# trong query param `loai` — đổi ở đây thì phải đổi cả
# `RADIOLOGY_KPI_DRILLDOWNS` bên front-end (paraclinical.constants.ts).
LOAI_CHI_DINH = "chi_dinh"
LOAI_TAT_CT = "tat_ct"
LOAI_HANG_CHO_CT = "hang_cho_ct"

LOAI_HOP_LE = (LOAI_CHI_DINH, LOAI_TAT_CT, LOAI_HANG_CHO_CT)


class RadiologyOrderDetail(ApiModel):
    """Một ca CĐHA trong bảng drill-down.

    MỘT HÌNH DẠNG CHO CẢ 3 LOẠI. Spec liệt kê tập cột khác nhau cho từng card
    (card TAT có thêm cột TAT, card hàng chờ không có cột trạng thái…), nhưng chỗ
    khác nhau đó là chuyện HIỂN THỊ. Tách thành 3 response model sẽ đẻ ra 3 schema
    Zod, 3 mapper và 3 nhánh union bên FE để phục vụ đúng một khác biệt: cột nào
    được vẽ. FE chọn cột theo `loai`, backend trả đủ.
    """

    # id_cdha — khoá DUY NHẤT của dòng, làm rowKey phía FE. Một bệnh nhân có nhiều
    # ca CĐHA nên `ma_benh_nhan` KHÔNG dùng làm khoá được (bài học m02/inpatients).
    id: str
    accession_number: str | None = None  # Accession DICOM — để tra trên PACS
    ma_benh_nhan: str
    ten_benh_nhan: str
    ten_nhom_dv_cdha: str                # CT / MRI / X-quang / Khác
    ma_dv_cdha: str
    ten_dv_cdha: str
    ten_trang_thai: str

    t_chi_dinh: str | None = None        # ISO datetime
    t_thuc_hien: str | None = None       # NULL = chưa chụp
    t_tra_kq: str | None = None          # NULL = chưa trả kết quả

    # TAT của chính ca này (phút), chỉ định → trả kết quả. NULL khi ca chưa trả kết
    # quả: "chưa có TAT" chứ KHÔNG phải TAT = 0.
    tat_phut: int | None = None
    # Ngưỡng chuẩn của DỊCH VỤ (dim_dich_vu_cdha.tat_tieu_chuan_phut) — theo từng
    # dịch vụ chứ không theo nhóm: CT sọ não và CT bụng có chuẩn khác nhau. NULL =
    # dịch vụ chưa được chốt chuẩn, khi đó `chenh_lech`/`qua_chuan` cũng NULL. Không
    # có chuẩn thì không có "đạt/không đạt", và lấy 0 làm chuẩn sẽ biến mọi ca thành
    # quá hạn.
    tat_tieu_chuan_phut: int | None = None
    chenh_lech: int | None = None
    qua_chuan: bool | None = None

    # Số phút ca này ĐÃ NẰM CHỜ (chỉ định → bây giờ). Chỉ có ở loai=hang_cho_ct.
    #
    # Spec ghi cột này là "TAT CT", nhưng ca chưa chụp thì CHƯA CÓ TAT — TAT cần mốc
    # trả kết quả. Con số thực sự dùng được ở bảng hàng chờ là thời gian đã chờ, nên
    # trả đúng thứ đó dưới đúng tên của nó thay vì gọi nhầm là TAT.
    cho_phut: int | None = None


class RadiologyOrdersDetailPage(ApiModel):
    """Envelope phân trang + phần tổng hợp của drawer."""

    items: list[RadiologyOrderDetail]
    page: int
    page_size: int
    total: int
    total_pages: int

    # Loại drill-down đang xem — FE dựa vào đây để chọn bộ cột.
    loai: str

    # ── Ba con số phải KHỚP CARD người dùng vừa bấm ─────────────────────────
    #
    # Tất cả tính TRƯỚC bộ lọc nhóm/trạng thái của người dùng, có chủ ý: người ta mở
    # drawer TỪ card, nên phần tổng phải luôn bằng card dù đang lọc gì. Tính lại
    # theo cách khác là cách chắc chắn nhất để card và drawer nói hai số khác nhau.

    # Số ca của NGÀY đang xem. Với loai=chi_dinh đây chính là con số trên card
    # ("18"); với loai=tat_ct nó là số ca trung bình được tính trên ("9 ca").
    tong_trong_ngay: int = 0
    # Chỉ loai=hang_cho_ct: tổng hàng chờ ở MỌI ngày = đúng con số card. Tách khỏi
    # `tong_trong_ngay` vì card không lọc ngày còn bảng thì có — gộp làm một thì
    # hoặc drawer lệch card, hoặc ca tồn từ hôm trước (đúng ca chờ lâu nhất) biến
    # mất khỏi tầm nhìn.
    tong_hang_cho: int | None = None
    # Chỉ loai=tat_ct: TAT trung bình = đúng con số card ("65 phút").
    tat_trung_binh: int | None = None
    # Số ca vượt ngưỡng chuẩn dịch vụ — lý do người ta mở drawer TAT ra.
    so_ca_qua_chuan: int = 0

    ngay: str | None = None          # ngày đang lọc (YYYY-MM-DD)
    ngay_bao_cao: str | None = None  # ngày mặc định = ngày có dữ liệu mới nhất

    # Danh mục dựng dropdown, lấy từ CHÍNH tập của ngày đó — không phải từ bảng dim.
    # Lấy từ dim sẽ đẻ ra lựa chọn chết (chọn vào ra 0 dòng mà không hiểu vì sao);
    # đúng bài học của dropdown Khoa ở m02.
    nhom_options: list[str] = []
    trang_thai_options: list[str] = []

    # 'CT' khi card đã khoá cứng modality (2 card CT), None khi lọc tự do. FE dùng
    # để khoá ô chọn nhóm lại thay vì để người dùng lọc ra một tập rỗng rồi tưởng
    # là hết việc.
    nhom_co_dinh: str | None = None
