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


# Registry: tên bảng raw ⇄ schema. Thêm dimension mới = thêm 1 dòng ở đây.
DIM_TABLES: dict[str, type[RawDim]] = {
    "dim_phong_ban": DimPhongBan,
    "dim_benh_nhan": DimBenhNhan,
    "dim_nhan_vien": DimNhanVien,
    "dim_trang_thai_xn": DimTrangThaiXn,
    "dim_tt_thanh_toan": DimTtThanhToan,
    "dim_trang_thai_kham": DimTrangThaiKham,
}

FACT_TABLES: dict[str, type[RawDim]] = {
    "fact_kham_chua_benh": FactKhamChuaBenh,
}

# Endpoint ingest phục vụ cả hai nhóm — tách dict ra chỉ để biết bảng nào là
# dim, bảng nào là fact khi cần liệt kê.
INGEST_TABLES: dict[str, type[RawDim]] = {**DIM_TABLES, **FACT_TABLES}


def table_fields(model: type[RawDim]) -> list[str]:
    return list(model.model_fields.keys())
