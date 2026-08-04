"""Schema 6 bảng Dimension bên thứ ba bắn sang.

Đây là RAW ZONE nên validate ở mức "vừa đủ": bắt buộc phải có các trường trong
spec (thiếu là reject để không nhận rác) và VẪN GIỮ các trường lạ
(extra="allow") — bên gửi kèm cột nào ta không mất cột đó.

KIỂU THÌ CÓ ÉP, VÀ ĐÂY LÀ CHỦ Ý (27/07/2026). Trước đây mỗi cột khai union kiểu
`int | str` / `bool | int` với lập luận "raw phải nguyên văn payload gốc". Hệ quả
thật sự ngoài đời: hai công cụ của CHÍNH TA gửi hai shape khác nhau — `simulator.py`
gửi `1` / `true` (kiểu Python thật), còn `seed_reset.py` đọc `seed/*.csv` bằng
`csv.DictReader` nên gửi `"1"` / `"true"` (CSV không mang kiểu). Cả hai đều lọt
union, nên raw chứa lẫn lộn cả hai. Phía lake đọc JSON bằng schema tường minh +
PERMISSIVE thì LỆCH KIỂU MỘT CỘT LÀ MẤT NGUYÊN DÒNG vào `_corrupt_record` — im
lặng, không exception, DAG vẫn xanh. Đúng một chu kỳ ~10.500 dòng bị loại như vậy.

Nên "trung thực" ở đây được định nghĩa lại: raw giữ nguyên GIÁ TRỊ và tập cột,
nhưng KIỂU thì chuẩn hoá về đúng một dạng ngay tại cửa API. Bên gửi bắn `1` hay
`"1"` đều được nhận (không 422, không bắt partner sửa gấp), nhưng thứ ghi xuống
raw luôn là một shape. Đổi lại: bên tiêu thụ không bao giờ phải rebuild bronze vì
một upstream đổi cách serialize.

NGUỒN SỰ THẬT VỀ KIỂU LÀ `silver.TABLE_SPECS`, không phải file này. Kiểu khai ở
đây phải khớp converter bên đó (`_str`/`_int`/`_bool`/`_float`); lệch là
`tools/check_ingest_contract.py` (điều 3) chặn ngay, khỏi phải tin vào việc nhớ
sửa cả hai chỗ.

Tên trường lấy đúng theo file spec Dimension của HDOS. Lưu ý `ma_thanh_toan_decs`
của dim_tt_thanh_toan: spec ghi "decs" (nhiều khả năng là typo của "desc") —
giữ nguyên để khớp với cái bên thứ ba gửi sang, đổi sau ở Silver nếu cần.
"""

from typing import Annotated, get_args

from pydantic import BaseModel, BeforeValidator, ConfigDict

# ── Ép kiểu về dạng canonical ─────────────────────────────────────────────────
#
# Chạy TRƯỚC validator của pydantic (BeforeValidator), nên annotation khai được
# kiểu THẬT (`int`) thay vì union `int | str`. Hai cái lợi tách bạch:
#   * `/tables` phơi ra được kiểu — union `int | str` thì phơi cái gì cũng vô nghĩa.
#   * `model_dump()` trả đúng kiểu canonical ⇒ router ghi raw là đã chuẩn hoá.
#
# Giá trị KHÔNG ép được thì TRẢ NGUYÊN nó, không nuốt lỗi: pydantic sẽ báo 422 với
# tên cột + giá trị cụ thể. Nuốt thành None ở đây là tái lập đúng cái bẫy im lặng
# mà cả thay đổi này sinh ra để chặn — chỉ khác là hỏng ở phía ta thay vì phía lake.


def _coerce_str(v):
    if v is None or isinstance(v, str):
        return v
    # bool phải xét TRƯỚC int (bool là subclass của int trong Python), và phải ra
    # "true"/"false" kiểu JSON chứ không phải "True"/"False" kiểu Python.
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    return v


def _coerce_int(v):
    if isinstance(v, bool):          # True -> 1, và chặn bool lọt xuống nhánh int
        return int(v)
    if v is None or isinstance(v, int):
        return v
    if isinstance(v, float):
        return int(v) if v.is_integer() else v
    if isinstance(v, str):
        s = v.strip()
        if s == "":                  # ô CSV rỗng = "không có giá trị", khớp _int() bên silver
            return None
        try:
            return int(s)
        except ValueError:
            try:                     # "1.0" từ Excel/CSV vẫn là số nguyên hợp lệ
                f = float(s)
            except ValueError:
                return v
            return int(f) if f.is_integer() else v
    return v


def _coerce_bool(v):
    if v is None or isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):  # bit 1/0 của spec partner
        return bool(v)
    if isinstance(v, str):
        s = v.strip().lower()
        if s == "":
            return None
        if s in ("true", "1", "t", "yes", "y"):
            return True
        if s in ("false", "0", "f", "no", "n"):
            return False
    return v


def _coerce_float(v):
    if isinstance(v, bool):
        return float(v)
    if v is None or isinstance(v, float):
        return v
    if isinstance(v, int):
        return float(v)
    if isinstance(v, str):
        s = v.strip()
        if s == "":
            return None
        try:
            return float(s)
        except ValueError:
            return v
    return v


Str = Annotated[str, BeforeValidator(_coerce_str)]
Int = Annotated[int, BeforeValidator(_coerce_int)]
Bool = Annotated[bool, BeforeValidator(_coerce_bool)]
Float = Annotated[float, BeforeValidator(_coerce_float)]


class RawDim(BaseModel):
    """Base: giữ lại mọi trường thừa mà bên gửi kèm theo."""

    model_config = ConfigDict(extra="allow")


class DimPhongBan(RawDim):
    ma_phong_ban: Str            # Mã phòng ban
    ten_phong_ban: str           # Tên phòng ban


class DimBenhNhan(RawDim):
    ma_benh_nhan: Str            # Mã bệnh nhân
    ten_benh_nhan: str           # Tên bệnh nhân


class DimNhanVien(RawDim):
    ma_nhan_vien: Str            # Mã nhân viên
    ten_nhan_vien: str           # Tên bác sĩ
    # Vai trò trong bệnh viện. CÓ NGỮ NGHĨA, không chỉ là nhãn: fact CLS phân biệt
    # bác sĩ theo vai trò — `fact_ket_qua_xn.ma_bs_dieu_tri` phải là "BS điều trị",
    # `fact_cdha.ma_bs_doc` phải là "BS đọc". Sai chuỗi này thì bảng CLS lọc ra rỗng.
    vai_tro: str
    # Khoa công tác -> dim_phong_ban.ma_phong_ban (vd K_NOI). Cột THÊM SAU theo spec
    # M03 nên khai optional như tiền lệ `is_su_dung` / `trang_thai_nhap_vien`: payload
    # cũ thiếu key ⇒ NULL chứ không 422.
    #
    # LƯU Ý có sẵn cột `khoa` bên silver (tên khoa dạng chữ) — hai cột KHÁC NHAU,
    # `ma_khoa` là mã để join, `khoa` là nhãn. Đừng join bằng `khoa`.
    ma_khoa: Str | None = None


class DimTrangThaiXn(RawDim):
    trang_thai_xn_id: Int        # Id trạng thái xét nghiệm
    # Chờ xét nghiệm / Đã lấy mẫu / Đang xét nghiệm / Đã trả kết quả / Đã duyệt KQ
    trang_thai_xn_desc: str


class DimTtThanhToan(RawDim):
    # Chưa tạm ứng / Đã tạm ứng / Đã thanh toán
    #
    # `Int`, KHÔNG phải `Str` — dù bảng dim này trước đây khai `str | int` (str đứng
    # trước). Đó là chỗ DUY NHẤT trong 197 cột mà schemas lệch với silver: silver
    # khai `pa.int32()`, và `fact_kham_chua_benh.ma_tt_thanh_toan` — cùng một cột
    # nghiệp vụ, dùng để join — lại khai `int | str`. Union che được lệch này vì cả
    # hai dạng đều lọt; bỏ union đi thì phải chọn, và silver là nguồn sự thật.
    ma_tt_thanh_toan: Int
    ma_thanh_toan_decs: str      # Mô tả trạng thái duyệt kế toán


class DimTrangThaiKham(RawDim):
    trang_thai_kham_id: Int              # Id trạng thái khám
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
    so_kham_benh_id: Str                  # PK - mã sổ khám
    benh_nhan_ma: Str                     # -> dim_benh_nhan.ma_benh_nhan
    benh_nhan_ten: str
    ma_nhan_vien: Str | None              # -> dim_nhan_vien (bác sĩ khám)
    ma_phong_ban: Str                     # -> dim_phong_ban
    trang_thai_kham_id: Int | None        # -> dim_trang_thai_kham
    trang_thai_xn_id: Int | None          # -> dim_trang_thai_xn (null nếu không chỉ định CLS)
    ma_tt_thanh_toan: Int | None          # -> dim_tt_thanh_toan
    trang_thai_ylenh_thuoc: str | None
    is_ca_cap_cuu: Bool
    is_phan_cong_KCB: Bool                # giữ nguyên cách viết hoa theo spec partner

    # Lượt khám này có dẫn tới nhập viện nội trú không (Yes/No). Cầu nối M01 → M02.
    #
    # KHAI OPTIONAL (`= None`) CÓ CHỦ Ý, khác 2 cờ ở trên: đây là cột THÊM SAU khi
    # bên gửi đã tích hợp xong. Bỏ default đi là mọi payload cũ — partner chưa kịp
    # cập nhật, bộ seed cũ, file Excel seed cũ — lập tức 422 và ingest
    # đứng hẳn. Khi bên gửi đã bắn ổn định trường này, siết lại thành
    # `Bool | None` (bỏ `= None`) để bắt lỗi thiếu key như các cột khác.
    trang_thai_nhap_vien: Bool | None = None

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
    ma_giuong_benh: Str                   # Mã giường bệnh (PK), vd G05
    ma_buong: str                         # Mã buồng, vd P201
    loai_giuong: str                      # Thường / Dịch vụ / Hồi sức

    # Giường đang có người nằm hay không (bit 1/0 bên spec partner).
    #
    # KHAI OPTIONAL (`= None`) CÓ CHỦ Ý, giống `trang_thai_nhap_vien` của
    # fact_kham_chua_benh: cột THÊM SAU khi bên gửi đã tích hợp xong 3 cột trên.
    # Bỏ default đi là mọi payload cũ — partner chưa cập nhật, bộ seed nội trú cũ,
    # Excel seed cũ — lập tức 422 và ingest nội trú đứng hẳn. Khi bên gửi đã bắn
    # ổn định thì siết lại thành `Bool | None` (bỏ `= None`).
    #
    # Đây là trạng thái TỨC THỜI của danh mục giường, không phải lịch sử: muốn biết
    # giường bị chiếm ngày nào thì dùng `fact_giuong_hang_ngay_snapshot.da_su_dung_flag`.
    is_su_dung: Bool | None = None


class DimDate(RawDim):
    ngay_key: Int                         # Khóa ngày YYYYMMDD (PK), vd 20260721
    ngay_day_du: str                      # Ngày đầy đủ YYYY-MM-DD
    ngay: Int                             # Ngày trong tháng
    thang: Int
    quy: Int
    nam: Int
    thu_trong_tuan: str                   # vd "Thứ Ba"
    is_cuoi_tuan: Bool
    is_ngay_le: Bool


class DimLoaiSuKienGiuong(RawDim):
    loai_su_kien_giuong_id: Int           # PK
    ten_loai_su_kien_giuong: str          # Gán giường / Đổi giường / Giải phóng


class DimTrangThaiDt(RawDim):
    trang_thai_dt_id: Int                 # PK
    ten_trang_thai_dt: str                # Mô tả trạng thái điều trị


class FactDieuTri(RawDim):
    """GRAIN = 1 lần nằm viện."""

    luot_dieu_tri_id: Int                 # PK
    ma_benh_nhan: Str                     # -> dim_benh_nhan
    ma_phong_ban: Str                     # -> dim_phong_ban
    ma_bac_si_dt: Str                     # -> dim_nhan_vien (bác sĩ điều trị)
    ma_giuong_benh: Str                   # -> dim_giuong_benh
    time_nhap_vien_dt: str                # ISO datetime — nhập viện điều trị
    # FK -> dim_trang_thai_dt.trang_thai_dt_id: 1 = đang điều trị, 0 = đã ra viện.
    # Silver ép về int (xem silver.py). Vẫn nhận bool để tương thích payload cũ gửi
    # true/false — _int(True)=1, _int(False)=0 nên giá trị vào kho vẫn đúng.
    trang_thai: Int
    time_ra_vien: str | None              # NULL nếu đang điều trị
    so_ngay_dt: Float | None              # số ngày điều trị

    # Cờ ca nguy kịch — TÁCH khỏi trang_thai (trang_thai chỉ còn Xuất viện/Đang ĐT).
    # Chỉ ca CÒN NẰM mới có thể nguy kịch. Optional (`= None`) theo tiền lệ cột thêm
    # sau (is_su_dung, trang_thai_nhap_vien): payload cũ thiếu key ⇒ NULL, không 422.
    is_nguy_kich: Bool | None = None


class FactGiuongThayDoi(RawDim):
    """GRAIN = 1 sự kiện gán/đổi/giải phóng giường."""

    thay_doi_giuong_id: Int               # PK
    luot_dieu_tri_id: Int                 # -> fact_dieu_tri
    ma_benh_nhan: Str                     # -> dim_benh_nhan
    loai_su_kien_giuong_id: Int           # -> dim_loai_su_kien_giuong
    ma_phong_ban: Str                     # -> dim_phong_ban
    ma_giuong_benh: Str                   # -> dim_giuong_benh
    time_bat_dau_nam: str                 # bắt đầu nằm giường
    time_ket_thuc_nam: str | None         # NULL nếu đang nằm
    so_ngay_dt: Float | None              # số ngày-giường của lượt nằm
    reason: str | None                    # lý do đổi/giải phóng


class FactGiuongHangNgaySnapshot(RawDim):
    """GRAIN = 1 giường × 1 ngày (ảnh chụp)."""

    snapshot_key: Int                     # PK
    ngay_key: Int                         # -> dim_date
    ma_giuong_benh_key: Str               # -> dim_giuong_benh
    ma_phong_ban: Str                     # -> dim_phong_ban
    da_su_dung_flag: Bool                 # giường có người nằm trong ngày
    ma_benh_nhan_key: Str | None          # NULL nếu giường trống
    luot_dieu_tri_id: Int | None          # NULL nếu giường trống
    so_gio_su_dung: Float | None              # số giờ giường bị chiếm trong ngày


# ── Cận lâm sàng: xét nghiệm & chẩn đoán hình ảnh (CLS) ─────────────────────
#
# Hai nhánh song song, cùng một hình dạng "nhóm → dịch vụ":
#   XN   : dim_nhom_xn      → dim_xet_nghiem   (+ dim_nguong_critical)
#   CĐHA : dim_nhom_dv_cdha → dim_dich_vu_cdha
# và một bảng trạng thái DÙNG CHUNG cho cả hai (dim_trang_thai_cls.loai).
#
# Các cột số (ref_*, critical_*, tat_*) khai `| None` KHÔNG kèm default: thiếu key
# thì reject (lỗi phía gửi), gửi null thì nhận (chưa có ngưỡng là chuyện thật) —
# đúng quy ước đã dùng cho các cột time_* của fact_kham_chua_benh.


class DimNhomXn(RawDim):
    ma_nhom_xn: Str                          # Mã nhóm XN (PK), vd NHOM_HH
    ten_nhom_xn: str                         # Huyết học / Sinh hóa / Vi sinh
    # TAT (turnaround time) tiêu chuẩn của cả nhóm, tính bằng PHÚT. Đây là NGƯỠNG
    # cam kết, không phải số đo — TAT thực tế tính từ hiệu các mốc time_* của
    # fact (time_tra_ket_qua_xn − time_lay_mau), so với số này để biết trễ hạn.
    tat_tieu_chuan_phut: Int | None


class DimXetNghiem(RawDim):
    ma_dv_xn: Str                            # Mã dịch vụ xét nghiệm (PK), vd XN_GLU
    ten_xn: str                              # vd Glucose máu
    ma_nhom_xn: Str                          # -> dim_nhom_xn.ma_nhom_xn
    don_vi: str | None                       # Đơn vị đo, vd mmol/L
    # Khoảng THAM CHIẾU (bình thường) — ngoài khoảng này là bất thường nhưng chưa
    # chắc nguy kịch. Ngưỡng nguy kịch nằm ở dim_nguong_critical, rộng hơn hẳn.
    ref_low: Float | None                    # decimal(18,4)
    ref_high: Float | None


class DimNguongCritical(RawDim):
    """Ngưỡng NGUY KỊCH (critical value) — vượt là phải báo động lâm sàng ngay.

    Tách khỏi dim_xet_nghiem vì không phải XN nào cũng có ngưỡng nguy kịch: bảng
    này thưa hơn, quan hệ 1-1 nhưng tuỳ chọn.
    """

    # PK, đồng thời FK -> dim_xet_nghiem.ma_dv_xn. LƯU Ý tên cột LỆCH giữa 2 bảng
    # (`ma_xn` vs `ma_dv_xn`) — giữ nguyên theo spec partner, join phải viết tay.
    ma_xn: Str
    critical_low: Float | None               # decimal(18,4)
    critical_high: Float | None
    don_vi: str | None                       # lặp lại đơn vị để đối chiếu với dim_xet_nghiem


class DimNhomDvCdha(RawDim):
    ma_nhom_dv_cdha: Str                     # Mã nhóm CĐHA (PK), vd MOD_CT
    ten_nhom_dv_cdha: str                    # CT / MRI / X-quang


class DimDichVuCdha(RawDim):
    ma_dv_cdha: Str                          # Mã dịch vụ CĐHA (PK), vd CT_SO_NAO
    ten_dv_cdha: str                         # vd CT sọ não không cản quang
    # -> dim_nhom_dv_cdha.ma_nhom_dv_cdha. LẠI LỆCH TÊN: spec gọi cột này là
    # `ma_modality` còn bảng nhóm gọi PK là `ma_nhom_dv_cdha` (cùng giá trị MOD_CT).
    ma_modality: Str
    tat_tieu_chuan_phut: Int | None          # TAT tiêu chuẩn (phút), theo từng dịch vụ


class DimTrangThaiCls(RawDim):
    """Trạng thái CLS dùng chung XN + CĐHA, phân biệt bằng cột `loai`.

    Bộ trạng thái KHÔNG bằng nhau giữa 2 loại:
      XN   : Đã chỉ định · Đã lấy mẫu · Đang thực hiện · Trả kết quả  (4)
      CĐHA : Đã chỉ định · Đang thực hiện · Trả kết quả               (3, không lấy mẫu)

    KHÁC dim_trang_thai_xn đang có (`trang_thai_xn_id` kiểu int) — bảng này khoá
    kiểu chuỗi (TT_TRAKQ) và bao cả CĐHA. Chưa thay thế bảng cũ vì
    `fact_kham_chua_benh.trang_thai_xn_id` vẫn FK sang đó; hai bảng sống song song
    tới khi bên gửi chốt chuyển hẳn.
    """

    # PK là MỘT cột — nên mã trạng thái phải duy nhất TOÀN BẢNG, không được trùng
    # giữa XN và CĐHA. Nếu partner dùng lại cùng mã cho 2 loại thì upsert theo khoá
    # này sẽ đè mất một dòng; lúc đó phải đổi key thành (ma_trang_thai, loai).
    ma_trang_thai: Str
    ten_trang_thai: str
    loai: str                                # XN / CĐHA


class DimTime(RawDim):
    """Danh mục KHUNG GIỜ trong ngày (mục 12 spec M03).

    Bảng duy nhất trỏ tới nó hiện giờ là `fact_pacs_storage.time_key` — trước đây
    fact đó nạp được nhưng join ra giờ thì không có gì để join (đã ghi trong
    docstring của nó). Khai bảng này là bịt nốt chỗ hổng đó.

    `time_key` là HHMM dạng SỐ (1430 = 14:30), KHÔNG phải chuỗi "14:30" — 0930 gửi
    dạng chuỗi có số 0 đứng đầu sẽ thành 930 khi ép int, lệch mất một khung giờ.
    """

    time_key: Int                            # PK, HHMM (vd 1430)
    gio: Int                                 # 14
    phut: Int                                # 30
    khung_gio: str | None                    # vd "Ca chiều"


class FactKetQuaXn(RawDim):
    """GRAIN = 1 kết quả xét nghiệm (1 dòng / 1 chỉ số XN của 1 phiếu).

    ⚠️ MỌI MỐC `t_*` PHẢI LÀ ISO-8601 ĐỦ NGÀY GIỜ ('2026-07-24T08:15:00'). Spec
    ví dụ ghi tắt '08:15' — gửi đúng như thế thì `datetime.fromisoformat` ném lỗi,
    Silver nuốt lỗi trả NULL và mốc BIẾN MẤT LẶNG LẼ, kéo theo tat_phut sai. Đây là
    lỗi im lặng, không có 422 để biết, nên phải chốt với bên gửi trước khi nạp thật.

    Các cột kết quả (gia_tri_*, ref_*, critical_*, is_*, tat_phut) và các mốc sau
    khai `| None` KHÔNG default: thiếu key thì reject, gửi null thì nhận — ca chưa
    trả kết quả là trạng thái THẬT, còn vắng key thường là lỗi phía gửi. Đúng quy
    ước đã dùng cho các time_* của fact_kham_chua_benh.
    """

    id_kq_xn: Int                            # PK - khoá kết quả XN
    ma_benh_nhan: Str                        # -> dim_benh_nhan
    # -> dim_xet_nghiem.ma_dv_xn. Spec ghi FK là "dim_dv_xet_nghiem" — KHÔNG có
    # bảng tên đó, bảng danh mục XN của ta tên `dim_xet_nghiem`. Cần partner xác nhận.
    ma_xn: Str
    ma_bs_dieu_tri: Str                      # -> dim_nhan_vien (vai_tro = BS điều trị)
    # -> dim_phong_ban. Spec ghi FK là "dim_khoa" — ta KHÔNG có bảng dim_khoa, khoa
    # nằm trong dim_phong_ban. Cần partner xác nhận trước khi join.
    ma_khoa_cd: Str
    ma_trang_thai_cls: Str                   # -> dim_trang_thai_cls (loai = XN)
    date_key_chi_dinh: Int                   # -> dim_date.ngay_key (YYYYMMDD)
    date_key_tra_kq: Int | None              # NULL khi chưa trả kết quả

    # Degenerate dimension: mã nghiệp vụ nằm thẳng trên fact, không có bảng dim.
    ma_mau: Str | None                       # mã mẫu / barcode
    ma_phieu_cd: Str | None                  # mã phiếu chỉ định

    # Kết quả: một chỉ số có thể định lượng (gia_tri_so) HOẶC định tính
    # (gia_tri_text = "Dương tính"), nên cả hai đều nullable — đừng giả định
    # gia_tri_so luôn có.
    gia_tri_so: Float | None
    gia_tri_text: str | None
    don_vi: str | None

    # Ngưỡng COPY vào fact lúc trả KQ (snapshot), CỐ Ý không join lại dim: dim đổi
    # ngưỡng về sau thì kết quả cũ vẫn phải giữ ngưỡng tại thời điểm đó.
    ref_low: Float | None                    # từ dim_xet_nghiem
    ref_high: Float | None
    critical_low: Float | None               # từ dim_nguong_critical
    critical_high: Float | None

    is_critical: Bool | None                 # ETL: ưu tiên cờ máy, không có thì so ngưỡng
    is_abnormal: Bool | None                 # ngoài khoảng ref_low..ref_high

    t_chi_dinh: str | None
    t_lay_mau: str | None                    # t0 — MỐC BẮT ĐẦU TAT của XN
    t_thuc_hien: str | None
    t_tra_kq: str | None                     # mốc kết thúc TAT
    # Bên gửi tính sẵn = DATEDIFF(MI, t_lay_mau, t_tra_kq). Nhận nguyên, KHÔNG tự
    # tính lại — nhưng nên đối chiếu định kỳ với hiệu 2 mốc để bắt lệch.
    tat_phut: Int | None


class FactCdha(RawDim):
    """GRAIN = 1 ca chẩn đoán hình ảnh.

    Cùng cảnh báo ISO-8601 như FactKetQuaXn — spec ví dụ ghi '09:00' là KHÔNG nạp được.

    ⚠️ HAI CHỖ SPEC TỰ MÂU THUẪN, đã khai theo mặt chữ và chờ partner chốt:
      1. TAT: dòng `t_thuc_hien` chú "bắt đầu TAT CĐHA" nhưng công thức cuối bảng
         ghi DATEDIFF(MI, t_chi_dinh, t_doc_xong) — mà `t_doc_xong` KHÔNG có trong
         danh sách cột. Ví dụ cũng không khớp: 09:00→09:35 là 35 phút, spec ghi 70.
      2. Tên cột trạng thái là `ma_trang_thai`, còn fact XN gọi `ma_trang_thai_cls`
         — cùng trỏ một bảng nhưng lệch tên. Giữ nguyên theo spec.
    """

    id_cdha: Int                             # PK - khoá ca CĐHA
    ma_benh_nhan: Str                        # -> dim_benh_nhan
    ma_dv_cdha: Str                          # -> dim_dich_vu_cdha
    ma_modality: Str                         # -> dim_nhom_dv_cdha.ma_nhom_dv_cdha
    ma_bs_doc: Str                           # -> dim_nhan_vien (vai_tro = BS đọc)
    ma_khoa_cd: Str                          # -> dim_phong_ban (spec ghi "dim_khoa")
    ma_trang_thai: Str                       # -> dim_trang_thai_cls (loai = CĐHA)
    date_key_chi_dinh: Int                   # -> dim_date.ngay_key
    date_key_tra_kq: Int | None
    ma_phieu_cd: Str | None
    accession_number: str | None             # Accession DICOM — degenerate

    t_chi_dinh: str | None
    t_thuc_hien: str | None
    t_tra_kq: str | None
    tat_phut: Int | None


class FactPacsStorage(RawDim):
    """GRAIN = 1 ảnh chụp dung lượng PACS tại (ngày, giờ). Không phải dữ liệu bệnh
    nhân — đây là số đo hạ tầng lưu trữ lấy từ hệ giám sát PACS.

    ⚠️ KHOÁ GHÉP (date_key, time_key) — bảng DUY NHẤT trong luồng ingest không có
    PK một cột. Máy upsert của Silver chỉ nhận khoá đơn, nên `TABLE_SPECS` tự sinh
    thêm cột `snapshot_key = "<date_key>_<time_key>"` làm khoá; xem `key_parts`
    trong silver.py. Bên gửi KHÔNG cần gửi cột đó.

    ⚠️ `time_key` trỏ `dim_time` — bảng này CHƯA ĐƯỢC KHAI trong luồng ingest (chưa
    có spec). Fact nạp được bình thường, nhưng join ra giờ thì chưa có gì để join.
    """

    date_key: Int                            # -> dim_date.ngay_key (YYYYMMDD)
    time_key: Int                            # -> dim_time (HHMM, vd 1400)
    dung_luong_da_dung_gb: Float | None
    tong_dung_luong_gb: Float | None
    # Tỷ lệ %, bên gửi tính sẵn = da_dung / tong * 100. Nhận nguyên để khớp con số
    # trên dashboard giám sát của họ, không tự tính lại.
    ty_le_su_dung: Float | None


# ── Phẫu thuật & gây mê (M04) ───────────────────────────────────────────────
#
# Cột chốt theo bộ sinh mock M04 của bên .66 (nay đã gỡ, thay bằng `seed/*.csv`),
# vốn ghi NDJSON
# THẲNG vào raw zone (không qua API này, vì lúc đó chưa có schema M04). Khai ở đây
# để cùng bộ bảng đó ingest được qua endpoint bình thường; tên cột phải khớp TỪNG
# CHỮ với mockgen, lệch một cái là Silver đọc ra NULL mà không có lỗi nào báo.
#
# mockgen sinh 8 bảng, nhưng `dim_date` của nó TRÙNG KHỚP HOÀN TOÀN `DimDate` đã
# khai cho M02 (cùng 9 cột) nên dùng lại, không khai bản M04 riêng — hai module
# chia nhau một bảng lịch là đúng ý đồ star schema.
#
# KHÔNG có cột mốc thời gian chi tiết (vào phòng / rạch da / đóng da): HIS không
# có dữ liệu, PM đã bỏ.
#
# VẬT TƯ thì CÓ, thêm sau mockgen: spec M04 đòi widget "Vật tư phòng mổ — kiểm kê
# tự động" (tên vật tư + số lượng dùng cho một ca), nên `dim_vat_tu` +
# `fact_vat_tu_phau_thuat` khai ở cuối khối này. Đây là vật tư ĐÃ DÙNG TRONG CA
# MỔ — không phải tồn kho: nhập/xuất/tồn vẫn thuộc M07, M04 chỉ ghi tiêu hao theo
# ca. `dim_dvt` (trước đây chưa fact nào trỏ tới) nay là đơn vị tính của hai bảng
# đó.


class DimPhongMo(RawDim):
    ma_phong_mo: Str                         # PK, vd OR_01
    ten_phong_mo: str                        # vd Phòng mổ 01


class DimDichVuPhauThuat(RawDim):
    """Danh mục dịch vụ phẫu thuật — bảng raw tên `dim_dich_vu` (KHÔNG có hậu tố).

    ⚠️ Tên bảng trống nghĩa: đã có `dim_dich_vu_cdha` bên CLS, nên `dim_dich_vu`
    trơn dễ bị hiểu nhầm là danh mục dịch vụ dùng chung. Giữ nguyên vì mockgen của
    partner đã ghi raw dưới tên đó; muốn đổi thành `dim_dv_phau_thuat` thì phải
    đổi cả hai bên cùng lúc.
    """

    ma_dv_phau_thuat: Str                    # PK, vd DV_PT01
    ten_dv_phau_thuat: str
    # Thời gian mổ TIÊU CHUẨN (phút) — là NGƯỠNG cam kết, không phải số đo. Thời
    # gian thực tế = time_ket_thuc − time_bat_dau trên fact, so với số này để biết
    # ca có kéo dài quá mức không. Cùng vai trò với tat_tieu_chuan_phut bên CLS.
    time_tieu_chuan_phau_thuat: Int | None


class DimTrangThaiPhongMo(RawDim):
    ma_trang_thai_phong_mo: Int              # PK: 1 Vệ sinh · 2 Sẵn sàng · 3 Đang mổ
    ten_trang_thai_phong_mo: str


class DimDvt(RawDim):
    """Đơn vị tính (Cái / Bộ / Chiếc).

    Đơn vị của `dim_vat_tu` / `fact_vat_tu_phau_thuat`. Danh mục ĐÓNG 3 mã: thêm
    đơn vị mới (Đôi, Gói, Sợi…) thì phải sửa cả seed lẫn màn hình đang hiển thị
    "Số lượng · đơn vị", nên cân nhắc quy về 3 mã này trước.
    """

    dvt_ma: Str                              # PK, vd DVT01
    dvt_ten: str


class DimTaiBien(RawDim):
    """Phân loại tai biến. Mã 0 = "Không" — tức MỌI ca đều có giá trị, không NULL.

    Vì thế tỷ lệ tai biến phải đếm `ma_tt_tai_bien <> 0`, KHÔNG phải `IS NOT NULL`.
    """

    ma_tt_tai_bien: Int                      # PK: 0 Không · 1 do PT · 2 do GM · 3 do thủ thuật
    mo_ta_tt_tai_bien: str


class DimTuVong(RawDim):
    """Phân loại tử vong. Cũng dùng mã 0 = "Không" như dim_tai_bien — đếm `<> 0`."""

    ma_tinh_trang_tv: Int                    # PK: 0 Không · 1 trên bàn mổ · 2 sau 24 giờ
    mo_ta_tinh_trang_tv: str


class FactPhauThuat(RawDim):
    """GRAIN = 1 DÒNG VẬT TƯ × 1 CA PHẪU THUẬT (bảng phẳng).

    ⚠️⚠️ ĐỔI HẠT 28/07/2026 theo yêu cầu chủ dự án: mọi thông tin ca mổ **và** vật
    tư tiêu hao ghim thẳng vào MỘT bản ghi, không tách bảng con. Trước đó hạt là
    1 ca mổ và vật tư nằm ở `fact_vat_tu_phau_thuat`.

    HỆ QUẢ PHẢI NHỚ — `ca_phau_thuat_id` KHÔNG CÒN DUY NHẤT:
      · một ca dùng 6 loại vật tư ⇒ 6 dòng, 22 cột cấp ca LẶP LẠI y hệt;
      · `count(*)` KHÔNG phải số ca mổ — phải `count(DISTINCT ca_phau_thuat_id)`;
      · `sum()`/`avg()` trên cột cấp ca (thời gian mổ…) bị NHÂN theo số vật tư;
      · lọc `ma_tt_tai_bien <> 0` rồi đếm dòng ⇒ đếm thừa gấp mấy lần.
    Repository của m04 xử lý bằng CTE `ca_mo` gộp về cấp ca trước khi đếm — xem
    `m04/common/repository.py`.

    Khoá upsert là GHÉP `(ca_phau_thuat_id, ma_vtth_phong_mo)`; `key_parts` bên
    `silver.py` tự dựng cột `ca_vtth_id`, BÊN GỬI KHÔNG CẦN GỬI.

    Ca mổ KHÔNG dùng vật tư nào thì vẫn gửi 1 dòng với 3 cột vật tư để trống —
    nếu không thì ca đó biến mất khỏi mọi thống kê.

    ⚠️ FK LỆCH TÊN với dim: fact gọi `ma_dich_vu` / `ten_dich_vu`, còn
    `dim_dich_vu` khai PK là `ma_dv_phau_thuat` / `ten_dv_phau_thuat`. Cùng giá trị
    (DV_PT01) nhưng join phải viết tay — đúng kiểu lệch đã gặp ở
    `dim_nguong_critical.ma_xn` vs `dim_xet_nghiem.ma_dv_xn`.

    `ma_phong_ban` là cột THÊM so với sheet Mart gốc của DA, đã thống nhất: không
    có FK khoa thì mọi thống kê theo khoa đều không tính được.

    7 cột nhân sự (bac_si_pt … dieu_duong) đều trỏ `dim_nhan_vien.ma_nhan_vien`.
    Hai cột phụ (`phu_mo_2`, `phu_me_2`) khai `| None` KHÔNG kèm default theo đúng
    quy ước chung: ca không có phụ mổ thứ hai là trạng thái THẬT (gửi null), còn
    vắng hẳn key thường là lỗi phía gửi nên để 422.
    """

    ca_phau_thuat_id: Str                    # PK, vd PT20260727-001
    benh_nhan_ma: Str                        # -> dim_benh_nhan.ma_benh_nhan
    benh_nhan_ten: str
    ma_phong_ban: Str                        # -> dim_phong_ban
    ma_phong_mo: Str                         # -> dim_phong_mo
    ma_dich_vu: Str                          # -> dim_dich_vu.ma_dv_phau_thuat (lệch tên)
    ten_dich_vu: str
    phuong_phap_pttt: str | None             # Mổ mở / Mổ nội soi / …
    phuong_phap_vo_cam: str | None           # Gây mê NKQ / Gây tê tủy sống / …

    # Mốc thời gian ISO-8601 ĐỦ NGÀY GIỜ. Cùng cảnh báo như FactKetQuaXn: gửi tắt
    # kiểu '09:00' thì `datetime.fromisoformat` ném lỗi, Silver nuốt và trả NULL —
    # mốc BIẾN MẤT LẶNG LẼ, không có 422 nào để lần ra.
    time_bat_dau_phau_thuat: str
    time_ket_thuc_phau_thuat: str | None     # NULL = ca ĐANG MỔ
    # Copy ngưỡng phút chuẩn từ dim_dich_vu vào fact (snapshot), CỐ Ý không join
    # lại dim: dim sửa định mức về sau thì ca cũ vẫn phải giữ ngưỡng lúc đó — cùng
    # lý do với ref_*/critical_* của fact_ket_qua_xn.
    time_tieu_chuan_phau_thuat: Int | None

    ma_trang_thai_phong_mo: Int | None        # -> dim_trang_thai_phong_mo

    # Kíp mổ & kíp mê — tất cả -> dim_nhan_vien.ma_nhan_vien
    bac_si_pt: Str
    phu_mo_1: Str | None
    phu_mo_2: Str | None
    bac_si_gay_me: Str
    phu_me_1: Str | None
    phu_me_2: Str | None
    dieu_duong: Str | None

    ma_tt_tai_bien: Int | None               # -> dim_tai_bien (0 = không)
    ma_tinh_trang_tv: Int | None             # -> dim_tu_vong (0 = không)
    ngay_key: Int                            # -> dim_date.ngay_key (YYYYMMDD)

    # ── Vật tư tiêu hao phòng mổ — phần làm bảng này thành PHẲNG ─────────────
    # Ba cột SỐ ÍT nhưng một ca có nhiều vật tư ⇒ chính chúng nhân dòng lên.
    ma_vtth_phong_mo: Str | None             # -> dim_vat_tu / dim_thuoc_vtyt (M07)
    dvt: Str | None                          # -> dim_dvt.dvt_ma
    so_luong_vtth: Float | None              # số lượng đã dùng trong ca


class DimVatTu(RawDim):
    """Danh mục vật tư dùng trong phòng mổ.

    Chỉ những mặt hàng THẤY TRONG CA MỔ (dụng cụ, tiêu hao, vật liệu cấy ghép) —
    KHÔNG phải danh mục kho đầy đủ của M07. Trùng mã với danh mục kho là chủ ý:
    khi M07 lên, `ma_vat_tu` là chỗ nối hai bên, không phải nối bằng tên.
    """

    ma_vat_tu: Str                           # PK, vd VT001
    ten_vat_tu: str
    nhom_vat_tu: str | None                  # Dụng cụ / Tiêu hao / Cấy ghép
    dvt_ma: Str | None                       # -> dim_dvt.dvt_ma


class FactVatTuPhauThuat(RawDim):
    """GRAIN = 1 DÒNG VẬT TƯ trên 1 ca mổ (mảnh vụn hơn `fact_phau_thuat`).

    Một ca có nhiều dòng, mỗi vật tư XUẤT HIỆN ĐÚNG MỘT LẦN trong ca (dùng nhiều
    đợt thì cộng dồn vào `so_luong`) — nhờ vậy đếm "ca có dùng vật tư X" bằng
    count dòng, không phải count distinct.

    ⚠️ KHÔNG CÓ CỘT NGÀY. Ngày của dòng vật tư = ngày của ca mổ, lấy bằng join
    `ca_phau_thuat_id` sang `fact_phau_thuat`. Cố ý không chép `ngay_key` xuống
    đây: `ngay_key` bên fact cha được SUY LẠI từ `time_bat_dau_phau_thuat` sau khi
    seed tịnh tiến thời gian, còn cột ngày chép sẵn chỉ dịch theo ngày — ca mổ
    đêm vắt qua nửa đêm là hai bên lệch nhau một ngày mà không ai báo.
    """

    vat_tu_ca_mo_id: Str                     # PK, vd PT20260727-001-01
    ca_phau_thuat_id: Str                    # -> fact_phau_thuat (ca dùng vật tư)
    ma_vat_tu: Str                           # -> dim_vat_tu
    # Snapshot tên tại thời điểm dùng, cùng lý do với `ten_dich_vu` bên fact cha:
    # danh mục đổi tên về sau thì báo cáo cũ vẫn phải in đúng tên lúc đó.
    ten_vat_tu: str
    so_luong: Int                            # số lượng đã dùng trong ca
    dvt_ma: Str | None                       # -> dim_dvt.dvt_ma (snapshot đơn vị)


# ── Kho thuốc & VTYT (M07) ──────────────────────────────────────────────────
#
# Danh mục KHO ĐẦY ĐỦ, khác hẳn `dim_vat_tu` của M04: bên kia chỉ là những thứ
# THẤY TRONG CA MỔ (tiêu hao theo ca, không có tồn/hạn/lô). Ở đây là nhập–xuất–tồn
# của cả bệnh viện: thuốc + vật tư y tế + hoá chất, có lô, có hạn dùng, có định
# mức tồn tối thiểu. Hai bảng nối nhau bằng MÃ (`ma_vat_tu` ⊂ `ma_thuoc_vtyt`),
# không nối bằng tên — đúng ý đồ đã ghi ở docstring `DimVatTu`.
#
# BỐN KHÁC BIỆT SO VỚI FILE SPEC — cố ý, không phải sót:
#
# 1. BỎ 4 KHOÁ THAY THẾ (`thuoc_vtyt_key`, `nhom_ABC_id`, `nhom_VEN_id`, `kho_id`).
#    Spec ghi chúng là "khoá định danh TỰ TĂNG". Luồng này không có chỗ nào tự
#    tăng được: bảng silver là Iceberg upsert theo khoá do BÊN GỬI mang sang, nên
#    một surrogate tự tăng sẽ phải do bên gửi tự cấp — và hai lần gửi lại cùng một
#    mặt hàng là hai số khác nhau, tức khoá thay thế TRÔI so với khoá nghiệp vụ.
#    Mọi công thức KPI trong spec đều join bằng `ma_*`, không cái nào dùng
#    surrogate, nên bỏ hẳn thay vì để 4 cột NULL vĩnh viễn. Tầng gold sau này muốn
#    có surrogate thì tự sinh lúc build — đó mới là chỗ của nó.
#
# 2. `fact_ton_kho_snapshot` ĐƯỢC THÊM `ngay_key`. Spec không có cột ngày nào,
#    trong khi chính công thức KPI của spec đòi "tại ngày chốt mới nhất" và
#    "DATEDIFF(han_su_dung, ngày chốt)". Không có cột ngày thì bảng chỉ giữ được
#    ĐÚNG MỘT lát cắt (lô sau đè lô trước) — mất luôn khả năng so kỳ, và hai dim
#    `dim_date`/`dim_time` mà spec liệt kê sẽ không có FK nào trỏ tới. Khuôn đã có
#    sẵn trong hệ thống: `fact_giuong_hang_ngay_snapshot` (grain = 1 giường × 1
#    ngày). Ở đây grain = 1 mặt hàng × 1 lô × 1 kho × 1 NGÀY.
#
# 3. KHÔNG thêm `time_key`. Kho chốt một lần mỗi ngày; thêm cột luôn mang đúng một
#    giá trị là cột chết, mà lại kéo theo `dim_time` vào khoá ghép. Cần chốt nhiều
#    lần trong ngày thì thêm sau — thêm cột là thay đổi được phép (điều 3 hợp đồng).
#
# 4. GIỮ NGUYÊN CÁCH VIẾT HOA `ma_nhom_ABC` / `ma_nhom_VEN` theo spec, y như
#    `is_phan_cong_KCB` của M01. Đã kiểm trên Trino .60: Iceberg giữ tên gốc nhưng
#    Trino trả về đã HẠ CHỮ THƯỜNG (`SHOW COLUMNS` cho ra `is_phan_cong_kcb`), nên
#    SQL phía repository phải viết `ma_nhom_abc` KHÔNG có nháy kép. Viết
#    `f.ma_nhom_ABC` trong SQL thì Trino tự hạ về thường và vẫn chạy; viết
#    `"ma_nhom_ABC"` CÓ nháy kép mới là thứ hỏng.
#
# ⚠️ VED hay VEN: tiêu đề màn hình spec ghi "ABC-VED", nhưng chính bảng phân nhóm
# của spec định nghĩa V|E|N (N = Non-essential). Dữ liệu theo VEN — đó là thứ có
# định nghĩa; "VED" chỉ là nhãn trên giao diện.


class DimPhanNhomAbc(RawDim):
    """Phân nhóm ABC — giá trị tiêu thụ. Danh mục ĐÓNG 3 mã: A | B | C.

    Cùng với VEN, đây là hai cột mà spec đánh dấu "HIS không định nghĩa": bệnh
    viện phải tự phân loại rồi bắn sang. Vì thế chúng khai `| None` ở
    `dim_thuoc_vtyt` — mặt hàng CHƯA phân loại là trạng thái thật, không phải lỗi.
    """

    ma_nhom_ABC: Str                         # PK: A | B | C
    mo_ta_nhom_ABC: str


class DimPhanNhomVen(RawDim):
    """Phân nhóm VEN — mức thiết yếu. Danh mục ĐÓNG 3 mã: V | E | N."""

    ma_nhom_VEN: Str                         # PK: V | E | N
    mo_ta_nhom_VEN: str


class DimKho(RawDim):
    """Kho vật lý. Một mặt hàng nằm ở nhiều kho ⇒ tồn của mặt hàng là TỔNG các kho."""

    ma_kho: Str                              # PK, vd KHO01
    ten_kho: str


class DimThuocVtyt(RawDim):
    """Danh mục thuốc / vật tư y tế / hoá chất — 1 dòng = 1 mã (SKU).

    `don_vi_tinh` là CHUỖI ("Viên", "Chai", "Ống", "Cái") chứ không phải FK sang
    `dim_dvt`: dim đó là danh mục ĐÓNG 3 mã của phòng mổ (Cái/Bộ/Chiếc), không phủ
    nổi đơn vị của kho dược. Trỏ FK sang đó thì 3/4 mặt hàng treo khoá.

    `sl_ton_min` là NGƯỠNG cảnh báo, không phải số đo — cùng vai trò với
    `time_tieu_chuan_phau_thuat` bên M04. So với tồn thực tế mới ra "sắp hết";
    đừng cộng hai thứ vào nhau.

    Nhóm cột đấu thầu (`co_dau_thau`, `so_qd_thau`, `so_luong_thau`,
    `don_gia_thau`) KHÔNG có KPI nào trong spec dùng tới. Khai vì spec có, và vì
    `don_gia_thau` là thứ duy nhất cho phép tính GIÁ TRỊ tồn kho về sau — nhưng
    hôm nay chưa endpoint nào đọc, đừng tưởng màn hình đang hiển thị chúng.
    """

    ma_thuoc_vtyt: Str                       # PK, vd T0001 / VT0402
    ten_thuoc_vtyt: str                      # tên thương mại / tên vật tư
    ten_hoat_chat: str | None                # chỉ thuốc mới có; VTYT/hoá chất = NULL
    ma_duong_dung: Str | None                # mã BYT, vd "1.01"
    duong_dung: str | None                   # Uống / Tiêm tĩnh mạch / …
    ham_luong: str | None                    # "500mg", "10mg/ml"
    so_dang_ky: Str | None                   # SĐK lưu hành / GPNK, vd VN-12345-20
    don_vi_tinh: str                         # Viên / Chai / Ống / Cái
    ma_nhom_byt: Str | None                  # nhóm đấu thầu theo BYT: "Nhóm 1"…
    phan_loai: str                           # Thuốc nội trú / VTYT hao phí / Hoá chất
    # Spec khai TINYINT 1/0. Nhận cả `1`, `"1"`, `true` (xem phần ép kiểu đầu file)
    # nhưng CHUẨN HOÁ về bool — mọi cờ khác trong luồng này đều là bool, và
    # `WHERE co_dau_thau` đọc rõ hơn `= 1`.
    co_dau_thau: Bool | None
    so_qd_thau: str | None                   # vd "QĐ/SNQN/145"
    so_luong_thau: Float | None
    don_gia_thau: Float | None               # VNĐ
    sl_ton_min: Float | None                 # định mức tồn tối thiểu (ngưỡng cảnh báo)
    ma_nhom_ABC: Str | None                  # -> dim_phan_nhom_abc (NULL = chưa phân loại)
    ma_nhom_VEN: Str | None                  # -> dim_phan_nhom_ven (NULL = chưa phân loại)


class FactTonKhoSnapshot(RawDim):
    """GRAIN = 1 mặt hàng × 1 LÔ × 1 KHO × 1 NGÀY chốt.

    ⚠️ KHOÁ GHÉP (ngay_key, ma_kho, ma_thuoc_vtyt, so_lo) — bảng thứ hai trong
    luồng có PK nhiều cột, sau `fact_pacs_storage`. `TABLE_SPECS` tự sinh cột
    `id_ton_kho` từ 4 cột đó (`key_parts`); BÊN GỬI KHÔNG CẦN GỬI `id_ton_kho`.

    ⚠️ TỒN CỦA MỘT MẶT HÀNG LÀ TỔNG CÁC DÒNG, không phải giá trị một dòng. Một mã
    thuốc có nhiều lô, mỗi lô có thể nằm ở nhiều kho. Viết `WHERE sl_ton_kho <= 0`
    để tìm hàng hết kho là SAI: mặt hàng còn 900 viên ở lô B vẫn bị đếm là hết chỉ
    vì lô A đã cạn. Phải gộp về mã trước rồi mới so ngưỡng — xem
    `m07/common/repository.py`.

    `han_su_dung` gắn với LÔ, nên hạn dùng "của một mặt hàng" là hạn SỚM NHẤT
    trong các lô CÒN TỒN (nguyên tắc FEFO). Lô đã hết (`sl_ton_kho <= 0`) mà vẫn
    tính hạn thì màn hình báo cận date cho thứ không còn trong kho.
    """

    ngay_key: Int                            # -> dim_date.ngay_key (YYYYMMDD), ngày chốt
    ma_thuoc_vtyt: Str                       # -> dim_thuoc_vtyt
    ma_kho: Str                              # -> dim_kho
    so_lo: Str                               # số lô của nhà sản xuất
    han_su_dung: str | None                  # ISO 'YYYY-MM-DD'; NULL = hàng không hạn
    sl_ton_kho: Float | None                 # số lượng tồn của (lô × kho) tại ngày chốt


# ── Chất lượng & An toàn người bệnh (M10) ───────────────────────────────────
#
# BA NGHIỆP VỤ RỜI NHAU, dùng chung bộ dim kỳ đánh giá — đừng gộp:
#   * 83 tiêu chí chất lượng BYT (QĐ 6858/QĐ-BYT 2016) — chấm theo QUÝ, phòng QLCL nộp.
#   * Giám sát nhiễm khuẩn bệnh viện (KSNK) — theo THÁNG, phòng KSNK nộp.
#   * Sự cố y khoa / near-miss — ghi nhận theo THỜI ĐIỂM, không theo kỳ.
#
# NĂM QUYẾT ĐỊNH KHÁC FILE SPEC — cố ý, không phải sót:
#
# 1. KHOÁ UPSERT LÀ MÃ NGHIỆP VỤ, KHÔNG PHẢI SURROGATE. Spec khai `id_tieu_chi`,
#    `id_ky_danh_gia`, `id_chi_tieu_ksnk`, `id_loai_su_co`, `id_phan_tieu_chi` là
#    "khoá định danh TỰ TĂNG". Luồng này upsert theo khoá do BÊN GỬI mang sang, mà
#    số tự tăng thì mỗi lần nạp lại là một số khác ⇒ nạp hai lần ra hai dòng. Nên
#    khoá là `ma_*` (chính spec cũng ghi `ma_tieu_chi` là "khoá đối chiếu khi
#    import"). Cột `id_*` VẪN GIỮ để không mất dữ liệu bên gửi có sẵn, nhưng nó chỉ
#    là số tham chiếu — không cột nào trong hệ thống join bằng nó.
#    (Khác M07: ở đó 4 surrogate bị BỎ HẲN. Ở đây spec dùng chúng trong công thức
#    KPI nên giữ lại cột, chỉ chuyển vai trò khoá.)
#
# 2. `fact_danh_gia_tieu_chi_chat_luong` — TÊN THEO MẪU FILE IMPORT, không phải
#    `fact_ket_qu_danh_gia_83` như bảng Fact ghi (chốt với chủ dự án 29/07/2026).
#    Hai chỗ trong spec đặt hai tên và hai bộ cột cho CÙNG một bảng; mẫu file
#    import là thứ phòng QLCL thật sự nộp nên nó thắng. Bộ cột là HỢP NHẤT của hai
#    bản: bảng Fact có `ma_phan`/`co_du_lieu`/`ban_ghi_hieu_luc`, mẫu import có
#    `ma_phong_ban`/`nguon_du_lieu`/`ghi_chu` — thiếu `ma_phong_ban` thì chính công
#    thức KPI của spec ("id_phong_ban = -1 Toàn viện") không viết được.
#
# 3. HAI FACT DÙNG KHOÁ GHÉP (`key_parts`), như `fact_ton_kho_snapshot`. Mẫu file
#    import KHÔNG có cột id — bắt phòng QLCL/KSNK tự cấp id là chắc chắn sai. Khoá
#    ghép dựng từ đúng GRAIN mà spec tuyên bố:
#       83 tiêu chí : (ma_ky, ma_tieu_chi, ma_phong_ban)
#       KSNK        : (ma_ky, ma_chi_tieu_ksnk, ma_phong_ban)
#
# 4. KHÔNG CHÉP `ten_tieu_chi` XUỐNG FACT dù mẫu import có cột đó. Trong file
#    import nó là chỗ cho người điền nhìn cho đỡ nhầm; nguồn sự thật là
#    `dim_tieu_chi_chat_luong`. Chép xuống fact thì sửa tên tiêu chí ở dim là hai
#    bên trôi khác nhau. (Khác `ten_dich_vu` bên M04 — cái đó là SNAPSHOT tên tại
#    thời điểm mổ, có lý do lịch sử; điểm chấm theo kỳ không cần snapshot tên.)
#
# 5. TÊN KHOÁ NGOẠI LỆCH GIỮA DIM VÀ FACT — giữ nguyên theo spec, và đây là BẪY:
#       dim_trang_thai_rca.ma_trang_thai  ⟵  fact_su_co_y_khoa.ma_trang_thai_RCA
#    Đúng kiểu lệch `ma_xn` ↔ `ma_dv_xn` (M03) và `ma_dich_vu` ↔ `ma_dv_phau_thuat`
#    (M04) đã vấp hai lần. Viết `ON d.ma_trang_thai_RCA = f.ma_trang_thai_RCA` là
#    join vào cột không tồn tại. Trino hạ tên về chữ thường nên SQL viết
#    `f.ma_trang_thai_rca` (KHÔNG bọc nháy kép — xem ghi chú `ma_nhom_ABC` ở trên).


class DimLoaiSuCo(RawDim):
    """Mức độ nghiêm trọng sự cố y khoa theo thang NC của Bộ Y tế.

    Danh mục ĐÓNG 4 mã. NC0 là near-miss (sự cố suýt xảy ra, chưa tới người
    bệnh); NC1–NC3 là sự cố đã xảy ra, nặng dần. `phan_loai_su_co` trên fact được
    suy từ đúng ranh giới này — xem `FactSuCoYKhoa`.
    """

    id_loai_su_co: Int | None                # số tham chiếu bên gửi, KHÔNG phải khoá
    ma_loai_su_co: Str                       # KHOÁ: NC0 | NC1 | NC2 | NC3
    loai_su_co_decs: str                     # spec ghi "decs" (typo của "desc") — giữ nguyên


class DimTrangThaiRca(RawDim):
    """Trạng thái phân tích nguyên nhân gốc (Root Cause Analysis) của một sự cố.

    ⚠️ PK ở đây tên `ma_trang_thai`, còn FK bên `fact_su_co_y_khoa` tên
    `ma_trang_thai_RCA`. Lệch tên cho cùng một khoá — giữ theo spec, join phải
    viết tay (bẫy #5 ở đầu khối).

    Danh mục ĐÓNG 4 trạng thái theo spec: đang điều tra · đã hoàn thành phân tích ·
    có hành động khắc phục · đã đóng hồ sơ. `la_da_dong` đánh dấu trạng thái CUỐI —
    có nó thì màn hình khỏi so chuỗi tiếng Việt để biết hồ sơ đã đóng hay chưa,
    và đổi cách diễn đạt mô tả không làm hỏng logic deadline.
    """

    ma_trang_thai: Str                       # KHOÁ: RCA_DTRA | RCA_PTICH | RCA_KPHUC | RCA_DONG
    mo_ta_trang_thai_RCA: str
    la_da_dong: Bool | None                  # True = hồ sơ đã đóng (trạng thái cuối)


class DimPhanTieuChiCl(RawDim):
    """5 PHẦN của bộ tiêu chí chất lượng BV: A(19) B(14) C(35) D(11) E(4) = 83."""

    id_phan_tieu_chi: Int | None             # số tham chiếu bên gửi, KHÔNG phải khoá
    ma_phan: Str                             # KHOÁ: A | B | C | D | E
    ten_phan: str
    so_tieu_chi: Int | None                  # số tiêu chí của phần (19/14/35/11/4)


class DimTieuChiChatLuong(RawDim):
    """83 tiêu chí của "Bộ tiêu chí chất lượng bệnh viện Việt Nam" phiên bản 2.0.

    `diem_toi_da` là THANG ĐIỂM của tiêu chí (5 với bộ 2.0). Đọc từ đây, KHÔNG
    hard-code 5 trên giao diện: phiên bản sau đổi thang là mọi màn hình sai một
    lượt mà không có gì báo. (Spec ghi tên cột này hai kiểu — `diem_toi_da` ở bảng
    Dimension, `so_muc_diem_toi_da` ở công thức KPI; lấy tên của bảng Dimension.)

    `la_tieu_chi_dac_thu` = 1 với 4 tiêu chí phần E (sản khoa, nhi khoa). Bệnh
    viện không có chuyên khoa đó thì KHÔNG áp dụng — và lúc đó chia cho 83 sẽ kéo
    điểm trung bình xuống sai. Cách chặn không nằm ở cột này mà ở `co_du_lieu` của
    fact: điểm trung bình chỉ tính dòng `co_du_lieu = 1`.
    """

    id_tieu_chi: Int | None                  # số tham chiếu bên gửi, KHÔNG phải khoá
    ma_tieu_chi: Str                         # KHOÁ: A1.1 / C10.2 / E2.1
    ten_tieu_chi: str
    ma_phan: Str                             # -> dim_phan_tieu_chi_cl
    ma_chuong: Str | None                    # A1 / C10 — nhóm giữa PHẦN và TIÊU CHÍ
    ten_chuong: str | None
    diem_toi_da: Int | None                  # thang điểm (5 với bộ 2.0)
    phien_ban_bo_tieu_chi: Str | None        # "2.0/QĐ6858-2016"
    la_tieu_chi_dac_thu: Bool | None         # True = phần E (đặc thù chuyên khoa)


class DimKyDanhGia(RawDim):
    """Kỳ đánh giá — DÙNG CHUNG cho cả 83 tiêu chí (quý) lẫn KSNK (tháng).

    `ma_ky` phải duy nhất TOÀN BẢNG vì hai loại kỳ ở chung một danh mục:
    "2026-Q2" (quý) và "2026-M07" (tháng) không bao giờ đụng nhau.

    ⚠️ KHÔNG CÓ CỘT "KỲ TRƯỚC" dù công thức KPI của spec nhắc tới
    `dim_ky_danh_gia.id_ky_truoc` (chốt với chủ dự án 29/07/2026). Kỳ liền trước
    SUY RA ĐƯỢC từ (`loai_ky`, `nam`, `so_ky`) — thêm cột là thêm chỗ để bên gửi
    điền sai, mà điền sai thì card so lệch kỳ và không có gì báo.

    `so_ky` là số thứ tự TRONG NĂM (quý 1–4, tháng 1–12). Có nó thì sắp xếp kỳ là
    phép so số, không phải cắt chuỗi `ma_ky` — cắt chuỗi thì "2026-Q10" hay đổi
    quy ước đặt mã một lần là hỏng thứ tự.
    """

    id_ky_danh_gia: Int | None               # số tham chiếu bên gửi, KHÔNG phải khoá
    ma_ky: Str                               # KHOÁ: 2026-Q2 | 2026-M07
    ten_ky: str                              # "Quý 2/2026" | "Tháng 7/2026"
    loai_ky: Str                             # THANG | QUY | NUA_NAM | NAM
    nam: Int
    so_ky: Int | None                        # thứ tự trong năm: quý 1–4, tháng 1–12
    ngay_bat_dau: str | None                 # ISO 'YYYY-MM-DD' — mốc đầu kỳ
    ngay_ket_thuc: str | None                # ISO 'YYYY-MM-DD' — mốc cuối kỳ


class DimChiTieuKsnk(RawDim):
    """Chỉ tiêu giám sát nhiễm khuẩn bệnh viện — danh mục 6 mã theo spec.

    BA CỘT QUYẾT ĐỊNH TÍNH ĐÚNG/SAI, đừng bỏ trống:

    * `he_so_quy_doi` — tỷ lệ = tử/mẫu × hệ số. 1000 với chỉ tiêu theo ngày-thiết
      bị (CLABSI/CAUTI/VAP), 100 với chỉ tiêu theo lượt (SSI, vệ sinh tay). Trộn
      hai hệ số vào một phép cộng là con số vô nghĩa.
    * `chieu_tot` — THAP_TOT với tỷ lệ nhiễm khuẩn, CAO_TOT với tuân thủ vệ sinh
      tay. Thiếu cột này thì giao diện tô màu ngược: vệ sinh tay 87% (tốt) bị báo
      đỏ vì "vượt ngưỡng 80".
    * `nhom_chi_tieu` — THIET_BI | PHAU_THUAT | TUAN_THU. HAI Rate tổng hợp chỉ
      gộp hai nhóm đầu; gộp cả TUAN_THU vào là cộng 1.842 lượt rửa tay vào tử số
      nhiễm khuẩn.

    `nguong_noi_bo` ưu tiên hơn `nguong_khuyen_cao_who` khi có — bệnh viện tự đặt
    đích chặt hơn WHO là chuyện thường.
    """

    id_chi_tieu_ksnk: Int | None             # số tham chiếu bên gửi, KHÔNG phải khoá
    ma_chi_tieu_ksnk: Str                    # KHOÁ: CLABSI|CAUTI|VAP|SSI|HAI_CHUNG|VST
    ten_chi_tieu_ksnk: str
    nhom_chi_tieu: Str | None                # THIET_BI | PHAU_THUAT | TUAN_THU
    ten_tu_so: str | None                    # "Số ca nhiễm khuẩn huyết liên quan catheter"
    ten_mau_so: str | None                   # "Số ngày catheter TMTT"
    he_so_quy_doi: Int | None                # 1000 | 100
    don_vi_tinh: str | None                  # "ca/1000 ngày-thiết bị"
    nguong_khuyen_cao_who: Float | None
    nguong_noi_bo: Float | None              # ưu tiên hơn ngưỡng WHO nếu có
    chieu_tot: Str | None                    # THAP_TOT | CAO_TOT — BẮT BUỘC trên thực tế


class FactSuCoYKhoa(RawDim):
    """GRAIN = 1 SỰ CỐ / near-miss được báo cáo.

    `phan_loai_su_co` ("Sự cố" / "Near-miss") LÀ CỘT DẪN XUẤT từ `ma_loai_su_co`
    (NC0 → Near-miss, còn lại → Sự cố). Giữ cột dù suy được, đúng như spec: đây là
    thứ hiện trên bảng và trong báo cáo gửi Sở, để bên gửi khai tường minh thì
    lệch quy ước là thấy ngay chứ không giấu trong một câu CASE. Bù lại phải kiểm
    nhất quán — `tools/seed_check.py` có bất biến cho đúng cặp này.

    `time_deadline_xu_ly` là HẠN CHÓT xử lý RCA, không phải mốc đã xử lý. Quá hạn
    hay chưa thì so với `time_ghi_nhan_su_co`… KHÔNG — so với BÂY GIỜ, và chỉ có
    nghĩa khi hồ sơ CHƯA đóng. Hồ sơ đã đóng thì deadline hết vai trò (màn hình
    hiện "DONE"), bất kể đóng trước hay sau hạn.

    KHÔNG CÓ `ma_benh_nhan`: spec cố ý không gắn sự cố với bệnh nhân cụ thể —
    báo cáo an toàn người bệnh là kênh phi trừng phạt, gắn định danh vào thì
    không ai dám báo cáo nữa. Đó là lý do nghiệp vụ, đừng "bổ sung cho đầy đủ".
    """

    id_su_co: Str                            # PK degenerate, vd "SC-26-0041" (hiện trên bảng)
    phan_loai_su_co: str                     # "Sự cố" | "Near-miss" — dẫn xuất từ NC
    ma_loai_su_co: Str                       # -> dim_loai_su_co (NC0..NC3)
    ma_trang_thai_RCA: Str | None            # -> dim_trang_thai_rca.ma_trang_thai (LỆCH TÊN)
    ma_phong_ban: Str                        # -> dim_phong_ban (khoa phát sinh sự cố)
    mo_ta_su_co: str                         # diễn giải sự cố — KHÁC dim.loai_su_co_decs
    time_ghi_nhan_su_co: str | None          # ISO 'YYYY-MM-DDTHH:MM:SS'
    time_deadline_xu_ly: str | None          # hạn chót hoàn thành RCA


class FactDanhGiaTieuChiChatLuong(RawDim):
    """GRAIN = 1 tiêu chí × 1 kỳ × 1 đơn vị chấm (khoa hoặc TOÀN VIỆN).

    ⚠️ KHOÁ GHÉP (ma_ky, ma_tieu_chi, ma_phong_ban) — `id_ket_qua_danh_gia` do
    `upsert_batch` tự dựng, BÊN GỬI KHÔNG CẦN GỬI. Mẫu file import của phòng QLCL
    không có cột id nào, và bắt họ tự cấp id là chắc chắn sai.

    `ma_phong_ban = 'TOAN_VIEN'` khi chấm ở CẤP VIỆN — đó là mức mà bộ 83 tiêu chí
    thật sự dùng để báo cáo Sở Y tế. Chuỗi "TOAN_VIEN" chứ không phải NULL: NULL
    trong khoá ghép làm dòng rơi khỏi filter upsert và chỉ được append (nạp lại =
    nhân đôi). Cũng KHÔNG dùng số -1 như công thức KPI của spec viết — cột này là
    varchar mã khoa, nhét số âm vào là kiểu giả.

    `diem_danh_gia` CÓ THỂ NULL: tiêu chí chưa đánh giá, hoặc bệnh viện không áp
    dụng (4 tiêu chí phần E). Cặp đôi với `co_du_lieu`:
        co_du_lieu = 1, diem có   → tính vào trung bình
        co_du_lieu = 0            → KHÔNG tính vào mẫu số (nếu không, không áp dụng
                                    4 tiêu chí phần E mà vẫn chia 83 là kéo điểm xuống sai)
    `ban_ghi_hieu_luc = 0` là bản ghi đã bị thay thế (chấm lại) — LỌC RA khỏi mọi
    phép tính, nếu không một tiêu chí chấm 2 lần bị đếm 2 lần.
    """

    ma_ky: Str                               # -> dim_ky_danh_gia (loai_ky = QUY)
    ma_tieu_chi: Str                         # -> dim_tieu_chi_chat_luong
    ma_phan: Str | None                      # -> dim_phan_tieu_chi_cl (suy được từ mã tiêu chí)
    ma_phong_ban: Str                        # -> dim_phong_ban, hoặc 'TOAN_VIEN'
    diem_danh_gia: Float | None              # 1–5; NULL = chưa đánh giá / không áp dụng
    co_du_lieu: Bool | None                  # True = có số liệu → vào mẫu số trung bình
    ban_ghi_hieu_luc: Bool | None            # False = bản ghi đã bị thay thế
    nguon_du_lieu: Str | None                # TU_DONG | NHAP_STRUCTURED | KHAO_SAT
    ghi_chu: str | None


class FactGiamSatNhiemKhuan(RawDim):
    """GRAIN = 1 chỉ tiêu KSNK × 1 kỳ (tháng) × 1 khoa.

    ⚠️ KHOÁ GHÉP (ma_ky, ma_chi_tieu_ksnk, ma_phong_ban) — `id_giam_sat` do
    `upsert_batch` tự dựng, bên gửi không cần gửi.

    ⚠️ BẮT BUỘC CÓ TỬ SỐ VÀ MẪU SỐ, không nhận mỗi `ty_le`. Tỷ lệ là số PHI CỘNG:
    trung bình cộng tỷ lệ của các khoa KHÔNG bằng tỷ lệ toàn viện. Có tử/mẫu thì
    gộp lên mức nào cũng tính lại đúng được; chỉ có tỷ lệ thì mọi con số tổng hợp
    đều sai một cách không sửa được.

    `ty_le` VẪN NHẬN, nhưng chỉ để ĐỐI CHIẾU với số ta tự tính (tử/mẫu × hệ số).
    Lệch nhau là dấu hiệu bên gửi hiểu khác định nghĩa mẫu số — thà thấy sớm.

    `ma_phong_ban = 'TOAN_VIEN'` cho chỉ tiêu chấm ở cấp viện (vệ sinh tay). Cùng
    lý do với bảng 83 tiêu chí: chuỗi, không phải NULL, không phải -1.
    """

    ma_ky: Str                               # -> dim_ky_danh_gia (loai_ky = THANG)
    ma_chi_tieu_ksnk: Str                    # -> dim_chi_tieu_ksnk
    ma_phong_ban: Str                        # -> dim_phong_ban, hoặc 'TOAN_VIEN'
    so_ca_nhiem_khuan: Int | None            # TỬ SỐ — số ca (hoặc số lượt tuân thủ với VST)
    so_ngay_nguy_co: Int | None              # MẪU SỐ — device-days / số ca PT / số cơ hội
    ty_le: Float | None                      # do bên gửi tính — CHỈ để đối chiếu
    nguong_ap_dung: Float | None             # trống → lấy ngưỡng trong dim_chi_tieu_ksnk
    dat_nguong: Bool | None                  # bên gửi tự kết luận; ta tính lại theo chieu_tot
    diem_danh_gia: Float | None              # điểm KSNK tự đánh giá (thang 5)
    ghi_chu: str | None


# ── Tài chính: doanh thu · viện phí · hồ sơ BHYT (M06) ──────────────────────
#
# BA NGHIỆP VỤ, một màn hình hai tab:
#   * Doanh thu realtime — `fact_thu_ngan` (thực thu) + `fact_ke_hoach_doanh_thu`.
#   * Chu kỳ doanh thu (RCM) — `fact_ra_soat_ho_so_bhyt`: clean claim rate,
#     denial rate, days in A/R, danh sách hồ sơ đang xử lý.
#   * Chi phí phát sinh — `fact_chi_dinh_dich_vu`. Spec ghi rõ "để lại để phân
#     tích Giá thành": HÔM NAY KHÔNG ENDPOINT NÀO ĐỌC BẢNG NÀY. Khai và nạp vì nó
#     là vế "chỉ định" của cặp "chỉ định vs thanh toán" mà chính card RPA nói tới,
#     và vì DRG/Profitability (spec đánh Display = No) sẽ cần nó.
#
# SÁU QUYẾT ĐỊNH KHÁC FILE SPEC — cố ý, không phải sót:
#
# 1. BỎ MỌI KHOÁ THAY THẾ TỰ TĂNG (`dich_vu_key`, `ma_benh_ICD10_id`,
#    `trang_thai_id`), theo đúng tiền lệ M07. Luồng này upsert theo khoá do BÊN
#    GỬI mang sang; số tự tăng thì nạp lại lần hai ra dòng thứ hai. Khoá là mã
#    nghiệp vụ (`ma_dich_vu`, `ma_benh_ICD10`, `ma_trang_thai_BHYT`).
#    NGOẠI LỆ CÓ LÝ DO: `dim_doi_tuong_thanh_toan.doi_tuong_key` GIỮ NGUYÊN kiểu
#    int. Bảng đó là danh mục ĐÓNG 4 dòng với id cố định do bên gửi ấn định (y như
#    `dim_tai_bien`, `dim_trang_thai_kham`), và nó KHÔNG có cột mã nào khác — khoá
#    duy nhất còn lại sẽ là `ten_doi_tuong`, tức đổi cách viết tên một lần là mọi
#    fact treo khoá.
#
# 2. FACT MANG ĐÚNG TÊN KHOÁ CỦA DIM, không mang tên `*_key` của spec. Spec viết
#    `benh_nhan_key` / `khoa_key` / `nhan_vien_key` / `dich_vu_key`; ở đây là
#    `ma_benh_nhan` / `ma_phong_ban` / `ma_nhan_vien` / `ma_dich_vu` — TRÙNG TÊN
#    PK của dim tương ứng. Lý do là kinh nghiệm đắt: hệ thống này đã có BA cặp
#    khoá lệch tên (`ma_xn`↔`ma_dv_xn`, `ma_dich_vu`↔`ma_dv_phau_thuat`,
#    `ma_trang_thai_RCA`↔`ma_trang_thai`), cặp nào cũng phải viết join bằng tay và
#    cặp nào cũng đã có người viết sai một lần. Không tạo thêm cặp thứ tư khi
#    không có gì bắt buộc.
#    Còn đúng MỘT chỗ giữ tên riêng: `fact_ra_soat_ho_so_bhyt.ma_benh_chinh` (trỏ
#    `dim_ma_benh_icd10.ma_benh_ICD10`) — ở đây VAI TRÒ "bệnh chính" là thông tin
#    thật, đặt tên `ma_benh_ICD10` thì thêm bệnh kèm theo về sau là hết chỗ.
#
# 3. `dot_dieu_tri_key` TRÊN FACT ĐỔI THÀNH `luot_dieu_tri_id`. `dim_dot_dieu_tri`
#    là SCD2 nên khoá của nó là khoá PHIÊN BẢN (đợt + mốc hiệu lực); trỏ fact vào
#    một phiên bản thì phiếu thu đóng đinh vào đối tượng thanh toán TẠI LÚC ĐÓ, và
#    mọi câu "đối tượng hiện hành" phải đi vòng. Fact trỏ vào khoá BỀN của đợt điều
#    trị (`fact_dieu_tri.luot_dieu_tri_id` của M02 — cùng lúc là chỗ nối M06 với
#    nội trú), còn phiên bản nào áp dụng thì suy bằng mốc thời gian. Đối tượng
#    thanh toán TẠI GIAO DỊCH vẫn có: `doi_tuong_key` nằm thẳng trên fact.
#
# 4. BỐN BẢNG FACT ĐỀU ĐƯỢC THÊM KHOÁ. Spec không khai PK cho bảng nào cả, mà
#    không có khoá thì upsert chỉ còn append — nạp lại một lô là nhân đôi doanh
#    thu. `id_chi_dinh` / `id_thu_ngan` / `ma_ho_so` do bên gửi mang sang;
#    `id_ke_hoach` do ingest tự dựng từ khoá ghép (`thang_key`, `ma_phong_ban`).
#    `ma_ho_so` không phải bịa ra: chính bảng "Hồ sơ BHYT đang xử lý" của spec có
#    cột Mã hồ sơ (BHYT-26-0841).
#
# 5. TÊN CỘT TRONG BẢNG FACT CỦA SPEC THẮNG PHẦN SQL CỦA SPEC — hai chỗ đặt hai
#    tên cho cùng một thứ, giống hệt chuyện đã gặp ở M10:
#        SQL viết          → cột thật ở đây
#        so_tien_de_nghi   → bhxh_de_nghi_tt
#        ngay_xuat_xml     → time_gui_ho_so
#        ngay_nhan_ket_qua → time_BHXH_tra_ket_qua
#        ly_do             → loi_RPA (lỗi RPA tự phát hiện) + de_xuat
#    Và `time_ra vien` (có dấu cách, hiển nhiên là lỗi gõ) → `time_ra_vien`.
#
# 6. `dim_dich_vu_vien_phi` — KHÔNG đặt tên `dim_dich_vu` như spec. Tên đó ĐÃ BỊ
#    CHIẾM bởi danh mục dịch vụ PHẪU THUẬT của M04 (PK `ma_dv_phau_thuat`), và hai
#    bảng này khác hẳn nhau: bên kia chỉ có dịch vụ mổ, bên này là danh mục THU
#    TIỀN của cả viện (Khám · CLS · Thuốc · VT · Giường · PTTT). Nạp đè lên nhau
#    thì mất danh mục mổ mà không có lỗi nào báo.


class DimDoiTuongThanhToan(RawDim):
    """Đối tượng thanh toán — danh mục ĐÓNG 4 dòng: BHYT · Viện phí · Dịch vụ · BH tư nhân.

    Giữ khoá int `doi_tuong_key` theo spec (ngoại lệ của quyết định #1 ở đầu
    khối): bảng không có cột mã nào khác, và id của một danh mục 4 dòng do bên gửi
    ấn định cố định — không phải số tự tăng theo lô nạp.

    `nhom` ("Có BH" / "Không BH") là thứ gộp 4 đối tượng về 2 nhóm trên biểu đồ cơ
    cấu. Suy từ tên được, nhưng suy bằng cách so chuỗi tiếng Việt thì thêm một đối
    tượng mới ("BH hưu trí") là rơi nhầm nhóm mà không có gì báo.
    """

    doi_tuong_key: Int                       # PK: 1..4
    ten_doi_tuong: str                       # BHYT | Viện phí | Dịch vụ | BH tư nhân
    nhom: Str | None                         # Có BH | Không BH


class DimDichVuVienPhi(RawDim):
    """Danh mục dịch vụ THU TIỀN của cả viện — 1 dòng = 1 mã dịch vụ nguồn HIS.

    ⚠️ TÊN BẢNG KHÔNG PHẢI `dim_dich_vu` như spec viết: tên đó đã là danh mục dịch
    vụ PHẪU THUẬT của M04 (xem `DimDichVuPhauThuat`). Đây là quyết định #6 ở đầu
    khối — đọc trước khi định "sửa lại cho khớp spec".

    `don_gia_chuan` là ĐƠN GIÁ NIÊM YẾT của danh mục, KHÔNG phải số đo. Đơn giá
    thật của một lần chỉ định nằm ở `fact_chi_dinh_dich_vu.don_gia` (snapshot lúc
    chỉ định) — cùng lý do với `time_tieu_chuan_phau_thuat` bên M04: danh mục sửa
    giá về sau thì hoá đơn cũ vẫn phải giữ giá lúc đó.
    """

    ma_dich_vu: Str                          # PK (mã nguồn HIS), vd XN001
    ten_dich_vu: str
    loai_dich_vu: Str                        # Khám | CLS | Thuốc | VT | Giường | PTTT
    don_gia_chuan: Float | None              # đơn giá niêm yết (VNĐ)


class DimMaBenhIcd10(RawDim):
    """Danh mục ICD-10. Khoá là chính mã bệnh — bỏ `ma_benh_ICD10_id` tự tăng.

    Viết hoa `ICD10` giữ theo spec, y như `ma_nhom_ABC` (M07) và `is_phan_cong_KCB`
    (M01). ⚠️ Trino trả tên cột đã HẠ CHỮ THƯỜNG nên SQL phải viết
    `ma_benh_icd10` KHÔNG bọc nháy kép; bọc `"ma_benh_ICD10"` mới là thứ làm hỏng câu.
    """

    ma_benh_ICD10: Str                       # PK, vd J18.9
    ma_benh_ICD10_ten: str                   # tên bệnh (spec đặt tên cột như vậy)


class DimTrangThaiHsBhyt(RawDim):
    """Trạng thái hồ sơ BHYT do CƠ QUAN BẢO HIỂM trả về — danh mục ĐÓNG 4 mã.

    `la_ket_qua_cuoi` là cột TÔI THÊM (spec không có), cùng vai trò với
    `dim_trang_thai_rca.la_da_dong` của M10: nó phân đôi "hồ sơ ĐÃ có kết quả đối
    soát" (Chấp nhận / Từ chối) với "chưa có" (Đang xử lý / Chưa gửi). Cả denial
    rate lẫn days-in-A/R đều lấy MẪU SỐ là nhóm đã có kết quả — không có cột này
    thì hai chỉ số phải so chuỗi tiếng Việt, và đổi cách diễn đạt mô tả một lần là
    hỏng cả hai mà không có gì báo.
    """

    ma_trang_thai_BHYT: Str                  # PK: CHAP_NHAN | TU_CHOI | DANG_XU_LY | CHUA_GUI
    mo_ta_trang_thai: str                    # CHẤP NHẬN | TỪ CHỐI | ĐANG XỬ LÝ | CHƯA GỬI
    la_ket_qua_cuoi: Bool | None             # True = BHXH đã trả kết quả (Chấp nhận/Từ chối)


class DimDotDieuTri(RawDim):
    """Đợt điều trị theo PHIÊN BẢN (SCD2) — mỗi lần đổi đối tượng thanh toán là 1 dòng.

    ⚠️ KHOÁ GHÉP (`luot_dieu_tri_id`, `hieu_luc_tu`) — `dot_dieu_tri_key` do
    `upsert_batch` tự dựng, BÊN GỬI KHÔNG CẦN GỬI. Spec khai `dot_dieu_tri_key` là
    "khoá theo version, tự tăng"; số tự tăng thì nạp lại lô cũ ra khoá mới và bản
    ghi nhân đôi — đúng bẫy đã ghi ở đầu khối M07.

    ⚠️ FACT KHÔNG TRỎ VÀO BẢNG NÀY (quyết định #3 ở đầu khối). Fact mang
    `luot_dieu_tri_id` — khoá BỀN của đợt điều trị; phiên bản nào áp dụng thì suy
    bằng mốc thời gian (`hieu_luc_tu <= mốc giao dịch < hieu_luc_den`).

    `benh_nhan_key` giữ hậu tố `_key` theo spec nhưng CHỨA `ma_benh_nhan` — đúng
    kiểu `fact_giuong_hang_ngay_snapshot.ma_benh_nhan_key` đã có.
    """

    luot_dieu_tri_id: Int                    # -> fact_dieu_tri.luot_dieu_tri_id (M02)
    benh_nhan_key: Str                       # -> dim_benh_nhan.ma_benh_nhan
    ngay_vao: str | None                     # ISO 'YYYY-MM-DD' — ngày vào viện
    doi_tuong_key: Int | None                # -> dim_doi_tuong_thanh_toan (dùng để JOIN)
    # Nhãn đối tượng tại phiên bản này, theo spec. Là SNAPSHOT tên, không phải khoá:
    # join bằng cột này là join bằng chuỗi tiếng Việt.
    doi_tuong_hien_hanh: str | None
    hieu_luc_tu: str                         # ISO datetime — SCD2
    hieu_luc_den: str | None                 # NULL = đang hiệu lực
    is_current: Bool | None


class FactChiDinhDichVu(RawDim):
    """GRAIN = 1 DỊCH VỤ được chỉ định cho 1 bệnh nhân tại 1 thời điểm.

    ⚠️ `thanh_tien` Ở ĐÂY LÀ CHI PHÍ PHÁT SINH (billed), KHÔNG PHẢI DOANH THU.
    Chính spec ghi "CHƯA phải doanh thu". Doanh thu chỉ có một nguồn duy nhất là
    `fact_thu_ngan` với `la_doanh_thu = true`; cộng hai bảng lại là đếm hai lần
    cùng một đồng tiền. Chênh lệch giữa hai bảng mới là thứ đáng nhìn — đó đúng là
    cái "chỉ định vs thanh toán lệch 1,2%" mà card RPA nói tới.

    HÔM NAY KHÔNG ENDPOINT NÀO ĐỌC BẢNG NÀY (spec: "để lại để phân tích Giá
    thành"). Vẫn khai và vẫn nạp — xem lý do ở đầu khối M06.

    `trang_thai` ("Đã thu" / "Chưa thu") là degenerate dimension: mã nghiệp vụ nằm
    thẳng trên fact, không có bảng dim. Đừng nhầm với `dim_tt_thanh_toan` của M01 —
    bảng đó nói về trạng thái TẠM ỨNG của cả lượt khám, còn cột này nói về MỘT dòng
    dịch vụ.
    """

    id_chi_dinh: Str                         # PK (bên gửi mang sang), vd CD20260727-00001
    date_key: Int                            # -> dim_date.ngay_key (ngày chỉ định)
    time_key: Int | None                     # -> dim_time (HHMM; dim_time hiện chốt theo GIỜ ⇒ HH00)
    ma_benh_nhan: Str                        # -> dim_benh_nhan
    ma_dich_vu: Str                          # -> dim_dich_vu_vien_phi
    ma_phong_ban: Str                        # -> dim_phong_ban (khoa chỉ định)
    ma_nhan_vien: Str | None                 # -> dim_nhan_vien (người chỉ định)
    doi_tuong_key: Int | None                # -> dim_doi_tuong_thanh_toan
    luot_dieu_tri_id: Int | None             # -> fact_dieu_tri; NULL = ngoại trú
    so_luong: Float | None
    don_gia: Float | None                    # snapshot đơn giá lúc chỉ định
    thanh_tien: Float | None                 # = so_luong × don_gia — CHI PHÍ, không phải doanh thu
    trang_thai: str | None                   # Đã thu | Chưa thu (degenerate)


class FactThuNgan(RawDim):
    """GRAIN = 1 DÒNG DỊCH VỤ trên 1 phiếu thu. NGUỒN DOANH THU DUY NHẤT của HDOS.

    `la_doanh_thu` LÀ CỘT QUAN TRỌNG NHẤT CỦA BẢNG NÀY. Một phiếu thu chưa chắc là
    doanh thu: tạm ứng là tiền GIỮ HỘ (bệnh nhân nộp trước, chưa tiêu thụ dịch vụ
    nào), hoàn ứng là trả lại, miễn giảm là ghi giảm. Cộng hết vào thì doanh thu
    ngày phình theo số lần bệnh nhân nạp tiền. Quy tắc spec:
        la_doanh_thu = true  ⟺  (loai_phieu = 'Thu tiền' và ca NGOẠI TRÚ)
                                HOẶC dòng thuộc phiếu QUYẾT TOÁN nội trú
    Cột này là DẪN XUẤT nhưng được lưu tường minh, cùng lý do với
    `fact_su_co_y_khoa.phan_loai_su_co` của M10: nó là thứ mọi truy vấn doanh thu
    lọc theo, để trong một câu CASE thì mỗi endpoint tự viết lại một kiểu.

    ⚠️ KIỂU BOOLEAN, không phải 1/0. SQL viết `WHERE f.la_doanh_thu`, KHÔNG viết
    `= 1` — Trino không so boolean với số nguyên, cả câu hỏng chứ không phải lệch số.

    SÁU CỘT TIỀN, KHÔNG ĐƯỢC CỘNG BỪA VÀO NHAU:
        thanh_tien = bhyt_tra + bh_tu_tra + bn_tra   (tổng dòng thu)
        bn_tra     = bncct + bntt                    (phần bệnh nhân, tách cùng chi trả / tự trả)
    Cộng cả 6 cột là đếm phần bệnh nhân ba lần.

    ⚠️ `bh_tu_tra` TÁCH RA TỪ 03/08/2026 — QUỸ BHYT ≠ BẢO HIỂM TƯ NHÂN.
    Trước đó bộ sinh đổ 70% doanh thu bảo hiểm tư nhân vào chính `bhyt_tra`, vì hợp
    đồng chưa có cột nào cho nó. Hậu quả đo trên .60: bảng "Doanh thu theo ngày" báo
    "Phần BHYT 167,06 triệu" còn biểu đồ phân loại báo nhóm BHYT 107,91 triệu —
    chênh 60,15 triệu là tiền BH tư nhân bị tính thành tiền quỹ BHYT.

    ⚠️ CỘT NÀY LỆCH KHỎI HỢP ĐỒNG GỐC CỦA ĐỐI TÁC. Dữ liệu thật họ bơm sang sẽ KHÔNG
    có `bh_tu_tra` → ingest để None và các truy vấn phải `coalesce(..., 0)`. Dòng cũ
    đã nạp cũng None, và KHÔNG tách ngược lại được: `bhyt_tra` của chúng đã trộn hai
    nguồn tiền, không còn thông tin để chia lại.

    `time_vao_vien` / `time_ra_vien` chép xuống đây theo spec để bảng đứng một mình
    vẫn trả lời được "phiếu này của đợt nằm viện nào" mà không phải join — với ca
    ngoại trú thì cả hai NULL.
    """

    id_thu_ngan: Str                         # PK (bên gửi mang sang), vd TN20260727-00001
    date_key: Int                            # -> dim_date.ngay_key (ngày thu)
    time_key: Int | None                     # -> dim_time (HHMM) — nguồn của biểu đồ theo giờ
    ma_benh_nhan: Str                        # -> dim_benh_nhan
    ma_dich_vu: Str | None                   # -> dim_dich_vu_vien_phi (NULL với phiếu tạm ứng)
    ma_phong_ban: Str                        # -> dim_phong_ban
    ma_nhan_vien: Str | None                 # -> dim_nhan_vien (người thu)
    doi_tuong_key: Int | None                # -> dim_doi_tuong_thanh_toan
    luot_dieu_tri_id: Int | None             # -> fact_dieu_tri; NULL = ngoại trú
    time_vao_vien: str | None                # ISO datetime; NULL với ngoại trú
    time_ra_vien: str | None                 # spec ghi "time_ra vien" (có dấu cách) — lỗi gõ
    so_phieu: Str                            # số phiếu thu (degenerate), vd PT-2026-04511
    loai_phieu: str                          # Thu tiền | Tạm ứng | Hoàn ứng | Miễn giảm
    thanh_tien: Float | None
    bhyt_tra: Float | None                   # QUỸ BHYT chi trả — chỉ đối tượng BHYT
    bh_tu_tra: Float | None = None           # BẢO HIỂM TƯ NHÂN chi trả — xem docstring
    bn_tra: Float | None
    bncct: Float | None                      # bệnh nhân CÙNG CHI TRẢ (phần đồng chi trả BHYT)
    bntt: Float | None                       # bệnh nhân TỰ TRẢ (ngoài phạm vi BHYT)
    la_doanh_thu: Bool | None                # cờ ghi nhận doanh thu — xem docstring


class FactRaSoatHoSoBhyt(RawDim):
    """GRAIN = 1 HỒ SƠ BHYT. Accumulating snapshot — dòng được CẬP NHẬT theo tiến độ.

    Khác mọi fact còn lại của hệ thống (transaction fact, ghi một lần rồi thôi):
    một hồ sơ đi qua đối soát nội bộ → gửi BHXH → nhận kết quả, và ba mốc đó lấp
    dần vào CÙNG MỘT DÒNG. Upsert theo `ma_ho_so` chính là thứ làm việc đó chạy
    được; đừng đổi sang append.

    BỐN MỐC THỜI GIAN, ĐỪNG DÙNG LẪN:
        time_doi_soat          — RPA/kế toán rà soát nội bộ (trước khi gửi)
        time_gui_ho_so         — gửi lên cổng BHXH   → t0 của Days in A/R
        time_BHXH_tra_ket_qua  — BHXH trả kết quả    → t1 của Days in A/R; NULL khi CHƯA GỬI
        time_vao_vien / time_ra_vien — của đợt điều trị, KHÔNG phải của hồ sơ

    `so_tien_rui_ro` CHỈ CÓ GIÁ TRỊ KHI `kq_ra_soat <> 'OK'` (spec). Card "Sai lệch
    RPA phát hiện" cộng đúng cột này với đúng điều kiện đó — bỏ điều kiện là cộng
    thêm những hồ sơ sạch có cột rủi ro sót lại từ lần rà soát trước.

    `lan_nop_dau` = TRUE nghĩa là hồ sơ chưa từng bị trả về, đây là lần nộp đầu
    tiên. Spec ghi ngược đời ("lần nộp đầu → Value: 0"), nhưng cột được đặt tên
    `lan_nop_dau` nên TRUE phải nghĩa là "đúng, lần đầu" — khai bool theo đúng tên
    cột, không theo con số ví dụ. Clean claim rate đếm chính cột này.
    """

    ma_ho_so: Str                            # PK, vd BHYT-26-0841 (hiện thẳng trên bảng)
    ma_benh_nhan: Str                        # -> dim_benh_nhan
    ma_phong_ban: Str                        # -> dim_phong_ban (khoa của hồ sơ)
    # -> dim_ma_benh_icd10.ma_benh_ICD10. Tên KHÁC PK của dim, và đây là chỗ duy
    # nhất của M06 cố ý lệch tên: "bệnh chính" là vai trò, không phải chỉ là mã.
    ma_benh_chinh: Str | None
    doi_tuong_key: Int | None                # -> dim_doi_tuong_thanh_toan
    ma_nhan_vien: Str | None                 # -> dim_nhan_vien (người giám định)
    luot_dieu_tri_id: Int | None             # -> fact_dieu_tri (M02)
    time_vao_vien: str | None
    time_ra_vien: str | None
    tong_chi: Float | None                   # tổng tiền chi của đợt
    bhxh_de_nghi_tt: Float | None            # ĐỀ NGHỊ BHXH thanh toán (spec SQL gọi so_tien_de_nghi)
    bn_tu_tra: Float | None                  # bệnh nhân tự trả + cùng chi trả
    kq_ra_soat: Str | None                   # kết quả RPA nội bộ: OK | Cần sửa
    so_tien_rui_ro: Float | None             # dự kiến bị xuất toán; chỉ có khi kq_ra_soat <> OK
    loi_RPA: str | None                      # mô tả lỗi RPA phát hiện (kéo từ báo cáo)
    de_xuat: str | None                      # đề xuất xử lý (kéo từ báo cáo)
    time_doi_soat: str | None
    time_gui_ho_so: str | None
    lan_nop_dau: Bool | None                 # True = lần nộp đầu tiên (clean claim)
    trang_thai_hien_tai: Str | None          # -> dim_trang_thai_hs_bhyt.ma_trang_thai_BHYT
    time_BHXH_tra_ket_qua: str | None        # NULL khi trạng thái là CHƯA GỬI


class FactKeHoachDoanhThu(RawDim):
    """GRAIN = 1 khoa × 1 THÁNG. Kế hoạch doanh thu do Phòng TCKT nhập.

    ⚠️ KHOÁ GHÉP (`thang_key`, `ma_phong_ban`) — `id_ke_hoach` do `upsert_batch`
    tự dựng, bên gửi không cần gửi. Không có khoá thì nhập lại kế hoạch tháng là
    cộng thêm một bản nữa và mọi tỷ lệ "% kế hoạch" tụt một nửa.

    ⚠️ `thang_key` LÀ YYYYMM (202607), KHÔNG PHẢI `ngay_key` YYYYMMDD. Spec ghi FK
    "dim_date (cấp tháng)" nhưng `dim_date` khoá theo NGÀY, nên không có dòng nào
    để join — muốn nối thì `nam * 100 + thang`. Đây là khác biệt phải nhớ khi tính
    KẾ HOẠCH NGÀY: mart chỉ có cấp tháng, kế hoạch ngày phải suy ra bằng cách chia
    đều cho số ngày trong tháng (chính spec ghi vậy), không phải một cột có sẵn.
    """

    thang_key: Int                           # YYYYMM, vd 202607
    ma_phong_ban: Str                        # -> dim_phong_ban
    ke_hoach_doanh_thu: Float | None         # VNĐ


# ── Nhân sự & Credentialing (M09) ────────────────────────────────────────────
#
# BỐN DIM + BA FACT. KHÔNG khai lại `dim_nhan_vien` / `dim_phong_ban` / `dim_date`
# / `dim_time` — M09 dùng chung bốn dim đã có, đúng như M06 dùng chung chúng.
#
# SPEC ĐÁNH KHOÁ THAY THẾ KIỂU SỐ (`id_nhan_vien` 20001, `id_khoa` 12,
# `id_ca_truc` 3…), NHƯNG Ở ĐÂY DÙNG KHOÁ TỰ NHIÊN DẠNG CHUỖI (`ma_nhan_vien`
# 'NV001', `ma_phong_ban` 'PB001'). Đây là chuyển đổi CÓ CHỦ Ý, không phải bỏ sót:
# toàn bộ 56 bảng đang chạy đều khoá tự nhiên (xem `fact_su_co_y_khoa` dùng
# `ma_loai_su_co` / `ma_phong_ban`), và `dim_nhan_vien` hiện có đúng `ma_nhan_vien`
# chứ không có `id_nhan_vien`. Khai theo spec thì M09 là module DUY NHẤT không
# join được với sáu module còn lại. Số thay thế là việc của tầng warehouse, không
# phải của cửa ingest.


class DimLoaiChungChi(RawDim):
    """Danh mục LOẠI chứng chỉ — CCHN, ACLS, chứng chỉ vận hành thiết bị…

    TÁCH KHỎI `dim_chung_chi_hanh_nghe` vì hai thứ khác cấp: đây là DANH MỤC
    (7 dòng, đổi vài năm một lần), còn kia là chứng chỉ CỦA TỪNG NGƯỜI (một dòng
    một tờ giấy). Gộp lại thì mỗi lần đổi tên loại phải sửa hàng trăm dòng.
    """

    ma_loai: Str                             # KHOÁ: CCHN | ACLS | BLS | CT | …
    ten_loai: str                            # "Chứng chỉ hành nghề"


class DimTrangThaiLamViec(RawDim):
    """Trạng thái làm việc tại một thời điểm — 10 giá trị theo spec.

    Spec liệt kê: Hành chính · Đang trực · Trực thường trú · Nghỉ phép · Nghỉ ốm ·
    Off ca · Thai sản · Không lương · Đào tạo (CME) · Công tác.

    `la_vang_mat` LÀ CỘT PHÂN LOẠI, và nó tồn tại để card "Đang nghỉ/phép" không
    phải hardcode danh sách chuỗi. Bốn trạng thái tính là vắng mặt: Nghỉ phép,
    Nghỉ ốm, Thai sản, Không lương. "Đào tạo (CME)" và "Công tác" thì KHÔNG —
    người đó vẫn đang làm việc cho bệnh viện, chỉ là không ở viện; gộp vào tỷ lệ
    nghỉ là thổi phồng con số mà lãnh đạo dùng để quyết định tuyển thêm.
    """

    ma_trang_thai: Str                       # KHOÁ: TT01..TT10
    ten_trang_thai: str                      # "Đang trực"
    la_vang_mat: Bool | None = None          # True = tính vào "Đang nghỉ/phép"


class DimCaTruc(RawDim):
    """Danh mục ca trực. `gio_ket_thuc` < `gio_bat_dau` nghĩa là ca QUA ĐÊM.

    Ca đêm 22:00–06:00 là ca vắt qua nửa đêm — mọi phép tính độ dài ca phải cộng
    24h khi thấy giờ kết thúc nhỏ hơn giờ bắt đầu, không thì ra độ dài âm.
    """

    ma_ca_truc: Str                          # KHOÁ: CA_SANG | CA_CHIEU | CA_DEM
    ten_ca: str                              # "Ca đêm"
    gio_bat_dau: str | None                  # 'HH:MM'
    gio_ket_thuc: str | None                 # 'HH:MM' — nhỏ hơn giờ đầu = qua đêm


class DimChungChiHanhNghe(RawDim):
    """GRAIN = 1 CHỨNG CHỈ của 1 nhân viên. Một người có thể có nhiều chứng chỉ.

    LÀ DIM CHỨ KHÔNG PHẢI FACT dù có mốc thời gian: nó mô tả một THUỘC TÍNH bền
    của nhân viên (tờ chứng chỉ đang giữ), không phải một sự kiện xảy ra trong kỳ.
    Spec cũng xếp nó ở cột Dimension.

    ⚠️ `co_con_hieu_luc` LÀ CỜ BÊN GỬI KHAI, KHÔNG PHẢI SỰ THẬT VỀ NGÀY. Nó ghi
    nhận chứng chỉ có bị thu hồi / đình chỉ hay không — một chứng chỉ còn hạn vẫn
    có thể hết hiệu lực. Phép so "sắp hết hạn 90 ngày" phải tính từ `ngay_het_han`
    so với hôm nay, KHÔNG được đọc cờ này thay thế; ngược lại chứng chỉ đã thu hồi
    thì không được hiện trong danh sách "còn hạn" chỉ vì ngày còn xa.

    `ngay_het_han` để None nghĩa là VÔ THỜI HẠN (vài loại chứng chỉ không hết
    hạn), không phải "chưa biết" — dòng đó phải bị loại khỏi cảnh báo 90 ngày chứ
    không tính thành quá hạn.
    """

    id_chung_chi: Str                        # PK degenerate, vd "CC-NV001-CCHN"
    ma_nhan_vien: Str                        # -> dim_nhan_vien
    ma_loai_chung_chi: Str                   # -> dim_loai_chung_chi.ma_loai
    ma_so_chung_chi: str | None              # số ghi trên tờ chứng chỉ
    ngay_cap: str | None                     # ISO 'YYYY-MM-DD'
    ngay_het_han: str | None                 # ISO; None = vô thời hạn
    co_con_hieu_luc: Bool | None = None      # cờ thu hồi/đình chỉ — xem docstring


class FactKpiVanHanh(RawDim):
    """GRAIN = 1 nhân viên × 1 THÁNG. Nguồn của bảng "Giám sát tuân thủ".

    `thang_key` LÀ YYYYMM, cùng quy ước `fact_ke_hoach_doanh_thu` và cùng cái bẫy:
    `dim_date` khoá theo NGÀY nên KHÔNG join thẳng được (spec ghi FK → dim_thoi_gian
    nhưng bảng đó không tồn tại ở đây).

    `kpi_muc_tieu` LÀ CỘT CỦA FACT, không phải hằng số 100 — mục tiêu KPI khác nhau
    theo vị trí và theo kỳ. Hardcode 100 trong service là chỗ làm mọi tỷ lệ "% đạt"
    sai với đúng những người có mục tiêu riêng.

    `ma_trang_thai_hoat_dong` là trạng thái TẠI THỜI ĐIỂM CHỐT THÁNG. Card "Đang
    nghỉ/phép" của spec ghi nhịp "Thời gian thực / Hằng ngày" nhưng bảng này chỉ có
    hạt THÁNG — nên con số đó là ảnh chụp cuối tháng gần nhất, và nhãn phải nói ra.
    Muốn realtime thật thì cần bảng chấm công theo ngày, chưa ai dựng.
    """

    # ⚠️ KHÔNG khai `id_kpi_van_hanh` — KHOÁ GHÉP (thang_key, ma_nhan_vien) nên
    # `upsert_batch` tự dựng id, bên gửi không gửi. Khai ở đây thành trường bắt
    # buộc thì mọi payload hợp lệ đều bị 422 "Field required" (đúng như
    # `FactKeHoachDoanhThu` cố ý không khai `id_ke_hoach`). Cột VẪN tồn tại trong
    # silver — xem `TABLE_SPECS`.
    thang_key: Int                           # YYYYMM
    ma_nhan_vien: Str                        # -> dim_nhan_vien
    ma_phong_ban: Str | None                 # -> dim_phong_ban (khoa lúc chốt kỳ)
    kpi_phan_tram: Float | None              # % đạt trong tháng
    kpi_muc_tieu: Float | None               # % mục tiêu — KHÔNG mặc định 100
    ma_trang_thai_hoat_dong: Str | None      # -> dim_trang_thai_lam_viec


class FactCaTrucKhoaNgay(RawDim):
    """GRAIN = 1 khoa × 1 ca × 1 NGÀY. Nguồn của card "Thiếu ca trực".

    `so_thieu` LÀ CỘT DẪN XUẤT (`so_dinh_bien - so_da_phan_cong`) và spec khai
    tường minh — giữ đúng vậy, cùng lập luận với `phan_loai_su_co` của M10: số này
    hiện thẳng trên thẻ cảnh báo nên để bên gửi khai thì lệch quy ước là thấy ngay.
    Bù lại phải kiểm bất biến; đừng tự tính lại trong SQL rồi lặng lẽ cho ra số
    khác cột đã nhận.

    KHÔNG kẹp âm ở tầng ingest: phân công THỪA người (so_da_phan_cong > định biên)
    là chuyện có thật và `so_thieu` âm chính là cách nó được ghi nhận. Tầng đọc mới
    là nơi lọc `so_thieu > 0` cho card "đang thiếu".
    """

    # KHÔNG khai `id_ca_truc_khoa` — khoá ghép, ingest tự dựng (xem FactKpiVanHanh).
    ngay_key: Int                            # YYYYMMDD -> dim_date.ngay_key
    ma_phong_ban: Str                        # -> dim_phong_ban
    ma_ca_truc: Str                          # -> dim_ca_truc.ma_ca_truc
    so_dinh_bien: Int | None                 # số người ca này cần
    so_da_phan_cong: Int | None              # số người đã xếp
    so_thieu: Int | None                     # định biên − đã phân công (có thể âm)


class FactCmeTichLuy(RawDim):
    """GRAIN = 1 nhân viên × 1 KỲ. Số giờ đào tạo liên tục đã tích luỹ.

    ⚠️ SPEC TỰ MÂU THUẪN VỀ ĐỊNH MỨC, và đó là lý do `dinh_muc_gio` phải là CỘT:
    bảng tổng quan ghi "CME (giờ/60)" (60 giờ), phần fact ghi "mặc định 48 giờ/2
    năm theo TT 22/2013/TT-BYT", còn tab CME progress lại nói "định mức trong 5
    năm". Ba con số cho một chỉ số. Đọc định mức TỪ DÒNG DỮ LIỆU thì mỗi kỳ khai
    đúng mức của kỳ đó và không chỗ nào phải chọn hộ một trong ba; hardcode 60
    trong service là đóng đinh đúng con số đang tranh cãi.

    `phan_tram_hoan_thanh` KHÔNG khai ở đây dù spec có liệt kê: nó là
    `so_gio_tich_luy / dinh_muc_gio * 100`, suy ra được nguyên vẹn từ hai cột ngay
    cạnh. Khác `so_thieu` của ca trực (số đó hiện thẳng lên thẻ và cần bên gửi
    chịu trách nhiệm) — tỷ lệ này chỉ dùng để tô màu, nên nhận thêm một cột nữa
    chỉ mở đường cho tử số, mẫu số và tỷ lệ nói ba chuyện khác nhau.

    `id_chung_chi_hanh_nghe` nối sang chứng chỉ mà giờ CME này gia hạn cho. Để
    None khi giờ tích luỹ chung, chưa gắn vào tờ nào.
    """

    # KHÔNG khai `id_cme_tich_luy` — khoá ghép, ingest tự dựng (xem FactKpiVanHanh).
    thang_key: Int                           # YYYYMM — kỳ chốt
    ma_nhan_vien: Str                        # -> dim_nhan_vien
    id_chung_chi_hanh_nghe: Str | None       # -> dim_chung_chi_hanh_nghe.id_chung_chi
    dinh_muc_gio: Int | None                 # giờ CME của kỳ — xem docstring
    so_gio_tich_luy: Int | None              # giờ đã tích luỹ tới cuối kỳ
    so_hieu_cc_dt: str | None                # số hiệu chứng chỉ ĐÀO TẠO
    ngay_cap_cc_dt: str | None               # ISO 'YYYY-MM-DD'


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
    # Cận lâm sàng (XN + CĐHA) — nhóm khai TRƯỚC dịch vụ cho khớp thứ tự nạp:
    # dịch vụ FK sang nhóm nên nạp nhóm trước thì tra cứu mới không hụt.
    "dim_nhom_xn": DimNhomXn,
    "dim_xet_nghiem": DimXetNghiem,
    "dim_nguong_critical": DimNguongCritical,
    "dim_nhom_dv_cdha": DimNhomDvCdha,
    "dim_dich_vu_cdha": DimDichVuCdha,
    "dim_trang_thai_cls": DimTrangThaiCls,
    "dim_time": DimTime,                     # khung giờ — fact_pacs_storage.time_key
    # Phẫu thuật & gây mê (M04) — KHÔNG khai lại `dim_date`, dùng chung bản M02.
    "dim_phong_mo": DimPhongMo,
    "dim_dich_vu": DimDichVuPhauThuat,       # tên bảng theo mockgen, không hậu tố
    "dim_trang_thai_phong_mo": DimTrangThaiPhongMo,
    "dim_dvt": DimDvt,
    "dim_vat_tu": DimVatTu,                  # FK sang dim_dvt ⇒ khai SAU dim_dvt
    "dim_tai_bien": DimTaiBien,
    "dim_tu_vong": DimTuVong,
    # Kho thuốc & VTYT (M07) — hai bảng phân nhóm khai TRƯỚC `dim_thuoc_vtyt` cho
    # khớp thứ tự nạp: danh mục FK sang chúng nên nạp nhóm trước thì tra cứu mới
    # không hụt (cùng lý do `dim_nhom_xn` đứng trước `dim_xet_nghiem`).
    "dim_phan_nhom_abc": DimPhanNhomAbc,
    "dim_phan_nhom_ven": DimPhanNhomVen,
    "dim_kho": DimKho,
    "dim_thuoc_vtyt": DimThuocVtyt,
    # Chất lượng & ATNB (M10) — `dim_phan_tieu_chi_cl` khai TRƯỚC
    # `dim_tieu_chi_chat_luong` (tiêu chí FK sang phần), cùng lý do
    # `dim_nhom_xn` đứng trước `dim_xet_nghiem`.
    "dim_loai_su_co": DimLoaiSuCo,
    "dim_trang_thai_rca": DimTrangThaiRca,
    "dim_phan_tieu_chi_cl": DimPhanTieuChiCl,
    "dim_tieu_chi_chat_luong": DimTieuChiChatLuong,
    "dim_ky_danh_gia": DimKyDanhGia,
    "dim_chi_tieu_ksnk": DimChiTieuKsnk,
    # Tài chính (M06). `dim_dot_dieu_tri` khai SAU `dim_doi_tuong_thanh_toan` cho
    # khớp thứ tự nạp (nó FK sang bảng đó), cùng lý do `dim_nhom_xn` đứng trước
    # `dim_xet_nghiem`. KHÔNG khai lại `dim_date`/`dim_time`/`dim_benh_nhan`/
    # `dim_phong_ban`/`dim_nhan_vien` — M06 dùng chung 5 dim đã có.
    "dim_doi_tuong_thanh_toan": DimDoiTuongThanhToan,
    "dim_dich_vu_vien_phi": DimDichVuVienPhi,   # KHÁC `dim_dich_vu` (mổ, M04)
    "dim_ma_benh_icd10": DimMaBenhIcd10,
    "dim_trang_thai_hs_bhyt": DimTrangThaiHsBhyt,
    "dim_dot_dieu_tri": DimDotDieuTri,          # SCD2, khoá ghép
    # Nhân sự & Credentialing (M09). `dim_loai_chung_chi` khai TRƯỚC
    # `dim_chung_chi_hanh_nghe` (chứng chỉ FK sang loại), cùng lý do
    # `dim_nhom_xn` đứng trước `dim_xet_nghiem`. KHÔNG khai lại `dim_nhan_vien`/
    # `dim_phong_ban`/`dim_date`/`dim_time` — M09 dùng chung 4 dim đã có.
    "dim_loai_chung_chi": DimLoaiChungChi,
    "dim_trang_thai_lam_viec": DimTrangThaiLamViec,
    "dim_ca_truc": DimCaTruc,
    "dim_chung_chi_hanh_nghe": DimChungChiHanhNghe,
}

FACT_TABLES: dict[str, type[RawDim]] = {
    "fact_kham_chua_benh": FactKhamChuaBenh,
    # Nội trú & giường (M02)
    "fact_dieu_tri": FactDieuTri,
    "fact_giuong_thay_doi": FactGiuongThayDoi,
    "fact_giuong_hang_ngay_snapshot": FactGiuongHangNgaySnapshot,
    # Cận lâm sàng (CLS)
    "fact_ket_qua_xn": FactKetQuaXn,
    "fact_cdha": FactCdha,
    "fact_pacs_storage": FactPacsStorage,
    # Phẫu thuật & gây mê (M04)
    "fact_phau_thuat": FactPhauThuat,
    "fact_vat_tu_phau_thuat": FactVatTuPhauThuat,   # con của fact_phau_thuat
    # Kho thuốc & VTYT (M07) — PK ghép, xem `key_parts` trong silver.py.
    "fact_ton_kho_snapshot": FactTonKhoSnapshot,
    # Chất lượng & ATNB (M10) — hai bảng cuối dùng PK ghép.
    "fact_su_co_y_khoa": FactSuCoYKhoa,
    "fact_danh_gia_tieu_chi_chat_luong": FactDanhGiaTieuChiChatLuong,
    "fact_giam_sat_nhiem_khuan": FactGiamSatNhiemKhuan,
    # Tài chính (M06). `fact_ke_hoach_doanh_thu` dùng PK ghép.
    "fact_chi_dinh_dich_vu": FactChiDinhDichVu,     # CHI PHÍ, không phải doanh thu
    "fact_thu_ngan": FactThuNgan,                   # nguồn doanh thu DUY NHẤT
    "fact_ra_soat_ho_so_bhyt": FactRaSoatHoSoBhyt,  # accumulating snapshot
    "fact_ke_hoach_doanh_thu": FactKeHoachDoanhThu,
    # Nhân sự & Credentialing (M09) — hai bảng đầu hạt THÁNG, bảng ca trực hạt NGÀY.
    "fact_kpi_van_hanh": FactKpiVanHanh,
    "fact_cme_tich_luy": FactCmeTichLuy,
    "fact_ca_truc_khoa_ngay": FactCaTrucKhoaNgay,
}

# Endpoint ingest phục vụ cả hai nhóm — tách dict ra chỉ để biết bảng nào là
# dim, bảng nào là fact khi cần liệt kê.
INGEST_TABLES: dict[str, type[RawDim]] = {**DIM_TABLES, **FACT_TABLES}


def table_fields(model: type[RawDim]) -> list[str]:
    return list(model.model_fields.keys())


_PY_JSON = {str: "string", int: "int", bool: "bool", float: "float"}


def _json_type(ann) -> str | None:
    """Kiểu JSON canonical của một annotation — bóc qua `Annotated` và `| None`.

    Đọc từ CHÍNH annotation của model chứ không giữ một bảng tra riêng: có bảng
    riêng là có thứ để quên cập nhật, mà quên ở đúng chỗ này thì `/tables` lại đi
    hứa với bên tiêu thụ một kiểu khác với kiểu ta thật sự ghi ra.
    """
    if ann in _PY_JSON:
        return _PY_JSON[ann]
    for a in get_args(ann):
        if a is type(None):
            continue
        t = _json_type(a)
        if t:
            return t
    return None


def table_types(model: type[RawDim]) -> dict[str, str]:
    """{tên cột: kiểu JSON} — kiểu mà raw zone ĐẢM BẢO ghi ra, không phải kiểu
    "được phép gửi" (gửi thì `"1"` hay `1` đều nhận, xem phần ép kiểu đầu file).

    Đây là thứ `fields` một mình không nói được, và chính khoảng trống đó đã để
    lọt sự cố 27/07: bên tiêu thụ ghim kiểu bronze theo lô payload ĐẦU TIÊN họ
    thấy, vì không có chỗ nào tra được kiểu chính thức.
    """
    return {
        name: _json_type(f.annotation) or "unknown"
        for name, f in model.model_fields.items()
    }
