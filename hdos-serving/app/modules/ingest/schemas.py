"""Schema 6 bảng Dimension bên thứ ba bắn sang.

Đây là RAW ZONE nên validate ở mức "vừa đủ": bắt buộc phải có các trường trong
spec (thiếu là reject để không nhận rác), nhưng KHÔNG ép kiểu chặt và VẪN GIỮ
các trường lạ (extra="allow") — raw phải bảo toàn nguyên vẹn payload gốc, việc
chuẩn hoá để Silver lo.

Tên trường lấy đúng theo file spec Dimension của HDOS. Lưu ý `ma_thanh_toan_decs`
của dim_tt_thanh_toan: spec ghi "decs" (nhiều khả năng là typo của "desc") —
giữ nguyên để khớp với cái bên thứ ba gửi sang, đổi sau ở Silver nếu cần.
"""

from pydantic import BaseModel, ConfigDict


class RawDim(BaseModel):
    """Base: giữ lại mọi trường thừa mà bên gửi kèm theo."""

    model_config = ConfigDict(extra="allow")


class DimPhongBan(RawDim):
    ma_phong_ban: str | int      # Mã phòng ban
    ten_phong_ban: str           # Tên phòng ban


class DimBenhNhan(RawDim):
    ma_benh_nhan: str | int      # Mã bệnh nhân
    ten_benh_nhan: str           # Tên bệnh nhân


class DimNhanVien(RawDim):
    ma_nhan_vien: str | int      # Mã nhân viên
    ten_nhan_vien: str           # Tên bác sĩ
    vai_tro: str                 # Vai trò trong bệnh viện


class DimTrangThaiXn(RawDim):
    trang_thai_xn_id: int | str  # Id trạng thái xét nghiệm
    # Chờ xét nghiệm / Đã lấy mẫu / Đang xét nghiệm / Đã trả kết quả / Đã duyệt KQ
    trang_thai_xn_desc: str


class DimTtThanhToan(RawDim):
    # Chưa tạm ứng / Đã tạm ứng / Đã thanh toán
    ma_tt_thanh_toan: str | int
    ma_thanh_toan_decs: str      # Mô tả trạng thái duyệt kế toán


class DimTrangThaiKham(RawDim):
    trang_thai_kham_id: int | str        # Id trạng thái khám
    trang_thai_kham_desc: str            # Đang chờ / Đang khám / Đã khám


class FactKhamChuaBenh(RawDim):
    """Một dòng = một lượt khám (một sổ khám). Bảng FACT đầu tiên của luồng này.

    Dim chỉ là danh mục nên không tính ra được chỉ số nào — mọi KPI của M01
    (tổng lượt khám, chờ khám TB, chờ max, số ca cấp cứu) đều tính từ bảng này,
    chủ yếu bằng HIỆU giữa các mốc `time_*`. Ví dụ:
        chờ khám = time_bat_dau_kham − time_dang_ky_kham

    Vì thế 10 cột `time_*` là BẮT BUỘC PHẢI CÓ MẶT, nhưng ĐƯỢC PHÉP NULL: một
    lượt khám đang dở thì các mốc phía sau chưa xảy ra. Khai `str | None` không
    kèm default nghĩa là "thiếu key thì reject, gửi null thì nhận" — đúng thứ ta
    cần, vì key vắng mặt thường là lỗi phía gửi, còn null là trạng thái thật.

    Không có cột triage P1/P2/P3: HIS Việt Nam không phân loại mức độ ưu tiên,
    đếm ca cấp cứu bằng `is_ca_cap_cuu`.
    """

    # Khoá & liên kết sang các dim
    so_kham_benh_id: str | int            # PK - mã sổ khám
    benh_nhan_ma: str | int               # -> dim_benh_nhan.ma_benh_nhan
    benh_nhan_ten: str
    ma_nhan_vien: str | int | None        # -> dim_nhan_vien (bác sĩ khám)
    ma_phong_ban: str | int               # -> dim_phong_ban
    trang_thai_kham_id: int | str | None  # -> dim_trang_thai_kham
    trang_thai_xn_id: int | str | None    # -> dim_trang_thai_xn (null nếu không chỉ định CLS)
    ma_tt_thanh_toan: int | str | None    # -> dim_tt_thanh_toan
    trang_thai_ylenh_thuoc: str | None
    is_ca_cap_cuu: bool | int
    is_phan_cong_KCB: bool | int          # giữ nguyên cách viết hoa theo spec partner

    # Lượt khám này có dẫn tới nhập viện nội trú không (Yes/No). Cầu nối M01 → M02.
    #
    # KHAI OPTIONAL (`= None`) CÓ CHỦ Ý, khác 2 cờ ở trên: đây là cột THÊM SAU khi
    # bên gửi đã tích hợp xong. Bỏ default đi là mọi payload cũ — partner chưa kịp
    # cập nhật, `tools/mockdata.py`, file Excel seed cũ — lập tức 422 và ingest
    # đứng hẳn. Khi bên gửi đã bắn ổn định trường này, siết lại thành
    # `bool | int | None` (bỏ `= None`) để bắt lỗi thiếu key như các cột khác.
    trang_thai_nhap_vien: bool | int | None = None

    # Mốc thời gian ISO-8601. Chỉ time_dang_ky_kham là luôn có — đã vào sổ khám
    # thì chắc chắn đã đăng ký; các mốc sau null khi lượt khám chưa đi tới đó.
    time_dang_ky_kham: str
    time_bat_dau_kham: str | None
    time_chi_dinh_cls: str | None
    time_lay_mau: str | None
    time_chay_may_xn: str | None
    time_tra_ket_qua_xn: str | None
    time_ra_ylenh: str | None
    time_thanh_toan: str | None
    time_xuat_thuoc: str | None
    time_hoan_thanh: str | None


# ── Nội trú & giường bệnh (M02) ──────────────────────────────────────────────


class DimGiuongBenh(RawDim):
    ma_giuong_benh: str | int             # Mã giường bệnh (PK), vd G05
    ma_buong: str                         # Mã buồng, vd P201
    loai_giuong: str                      # Thường / Dịch vụ / Hồi sức

    # Giường đang có người nằm hay không (bit 1/0 bên spec partner).
    #
    # KHAI OPTIONAL (`= None`) CÓ CHỦ Ý, giống `trang_thai_nhap_vien` của
    # fact_kham_chua_benh: cột THÊM SAU khi bên gửi đã tích hợp xong 3 cột trên.
    # Bỏ default đi là mọi payload cũ — partner chưa cập nhật, `tools/mockdata_noitru.py`,
    # Excel seed cũ — lập tức 422 và ingest nội trú đứng hẳn. Khi bên gửi đã bắn
    # ổn định thì siết lại thành `bool | int | None` (bỏ `= None`).
    #
    # Đây là trạng thái TỨC THỜI của danh mục giường, không phải lịch sử: muốn biết
    # giường bị chiếm ngày nào thì dùng `fact_giuong_hang_ngay_snapshot.da_su_dung_flag`.
    is_su_dung: bool | int | None = None


class DimDate(RawDim):
    ngay_key: int | str                   # Khóa ngày YYYYMMDD (PK), vd 20260721
    ngay_day_du: str                      # Ngày đầy đủ YYYY-MM-DD
    ngay: int | str                       # Ngày trong tháng
    thang: int | str
    quy: int | str
    nam: int | str
    thu_trong_tuan: str                   # vd "Thứ Ba"
    is_cuoi_tuan: bool | int
    is_ngay_le: bool | int


class DimLoaiSuKienGiuong(RawDim):
    loai_su_kien_giuong_id: int | str     # PK
    ten_loai_su_kien_giuong: str          # Gán giường / Đổi giường / Giải phóng


class DimTrangThaiDt(RawDim):
    trang_thai_dt_id: int | str           # PK
    ten_trang_thai_dt: str                # Mô tả trạng thái điều trị


class FactDieuTri(RawDim):
    """GRAIN = 1 lần nằm viện."""

    luot_dieu_tri_id: int | str           # PK
    ma_benh_nhan: str | int               # -> dim_benh_nhan
    ma_phong_ban: str | int               # -> dim_phong_ban
    ma_bac_si_dt: str | int               # -> dim_nhan_vien (bác sĩ điều trị)
    ma_giuong_benh: str | int             # -> dim_giuong_benh
    time_nhap_vien_dt: str                # ISO datetime — nhập viện điều trị
    # FK -> dim_trang_thai_dt.trang_thai_dt_id: 1 = đang điều trị, 0 = đã ra viện.
    # Silver ép về int (xem silver.py). Vẫn nhận bool để tương thích payload cũ gửi
    # true/false — _int(True)=1, _int(False)=0 nên giá trị vào kho vẫn đúng.
    trang_thai: int | bool
    time_ra_vien: str | None              # NULL nếu đang điều trị
    so_ngay_dt: float | int | str | None  # số ngày điều trị

    # Cờ ca nguy kịch — TÁCH khỏi trang_thai (trang_thai chỉ còn Xuất viện/Đang ĐT).
    # Chỉ ca CÒN NẰM mới có thể nguy kịch. Optional (`= None`) theo tiền lệ cột thêm
    # sau (is_su_dung, trang_thai_nhap_vien): payload cũ thiếu key ⇒ NULL, không 422.
    is_nguy_kich: bool | int | None = None


class FactGiuongThayDoi(RawDim):
    """GRAIN = 1 sự kiện gán/đổi/giải phóng giường."""

    thay_doi_giuong_id: int | str         # PK
    luot_dieu_tri_id: int | str           # -> fact_dieu_tri
    ma_benh_nhan: str | int               # -> dim_benh_nhan
    loai_su_kien_giuong_id: int | str     # -> dim_loai_su_kien_giuong
    ma_phong_ban: str | int               # -> dim_phong_ban
    ma_giuong_benh: str | int             # -> dim_giuong_benh
    time_bat_dau_nam: str                 # bắt đầu nằm giường
    time_ket_thuc_nam: str | None         # NULL nếu đang nằm
    so_ngay_dt: float | int | str | None  # số ngày-giường của lượt nằm
    reason: str | None                    # lý do đổi/giải phóng


class FactGiuongHangNgaySnapshot(RawDim):
    """GRAIN = 1 giường × 1 ngày (ảnh chụp)."""

    snapshot_key: int | str               # PK
    ngay_key: int | str                   # -> dim_date
    ma_giuong_benh_key: str | int         # -> dim_giuong_benh
    ma_phong_ban: str | int               # -> dim_phong_ban
    da_su_dung_flag: bool | int           # giường có người nằm trong ngày
    ma_benh_nhan_key: str | int | None    # NULL nếu giường trống
    luot_dieu_tri_id: int | str | None    # NULL nếu giường trống
    so_gio_su_dung: float | int | str | None  # số giờ giường bị chiếm trong ngày


# Registry: tên bảng raw ⇄ schema. Thêm dimension mới = thêm 1 dòng ở đây.
DIM_TABLES: dict[str, type[RawDim]] = {
    "dim_phong_ban": DimPhongBan,
    "dim_benh_nhan": DimBenhNhan,
    "dim_nhan_vien": DimNhanVien,
    "dim_trang_thai_xn": DimTrangThaiXn,
    "dim_tt_thanh_toan": DimTtThanhToan,
    "dim_trang_thai_kham": DimTrangThaiKham,
    # Nội trú & giường (M02)
    "dim_giuong_benh": DimGiuongBenh,
    "dim_date": DimDate,
    "dim_loai_su_kien_giuong": DimLoaiSuKienGiuong,
    "dim_trang_thai_dt": DimTrangThaiDt,
}

FACT_TABLES: dict[str, type[RawDim]] = {
    "fact_kham_chua_benh": FactKhamChuaBenh,
    # Nội trú & giường (M02)
    "fact_dieu_tri": FactDieuTri,
    "fact_giuong_thay_doi": FactGiuongThayDoi,
    "fact_giuong_hang_ngay_snapshot": FactGiuongHangNgaySnapshot,
}

# Endpoint ingest phục vụ cả hai nhóm — tách dict ra chỉ để biết bảng nào là
# dim, bảng nào là fact khi cần liệt kê.
INGEST_TABLES: dict[str, type[RawDim]] = {**DIM_TABLES, **FACT_TABLES}


def table_fields(model: type[RawDim]) -> list[str]:
    return list(model.model_fields.keys())
