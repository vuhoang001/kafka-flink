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
    ma_khoa: str | int | None = None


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
    # cập nhật, bộ seed cũ, file Excel seed cũ — lập tức 422 và ingest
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
    # Bỏ default đi là mọi payload cũ — partner chưa cập nhật, bộ seed nội trú cũ,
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
    ma_nhom_xn: str | int                    # Mã nhóm XN (PK), vd NHOM_HH
    ten_nhom_xn: str                         # Huyết học / Sinh hóa / Vi sinh
    # TAT (turnaround time) tiêu chuẩn của cả nhóm, tính bằng PHÚT. Đây là NGƯỠNG
    # cam kết, không phải số đo — TAT thực tế tính từ hiệu các mốc time_* của
    # fact (time_tra_ket_qua_xn − time_lay_mau), so với số này để biết trễ hạn.
    tat_tieu_chuan_phut: int | str | None


class DimXetNghiem(RawDim):
    ma_dv_xn: str | int                      # Mã dịch vụ xét nghiệm (PK), vd XN_GLU
    ten_xn: str                              # vd Glucose máu
    ma_nhom_xn: str | int                    # -> dim_nhom_xn.ma_nhom_xn
    don_vi: str | None                       # Đơn vị đo, vd mmol/L
    # Khoảng THAM CHIẾU (bình thường) — ngoài khoảng này là bất thường nhưng chưa
    # chắc nguy kịch. Ngưỡng nguy kịch nằm ở dim_nguong_critical, rộng hơn hẳn.
    ref_low: float | int | str | None        # decimal(18,4)
    ref_high: float | int | str | None


class DimNguongCritical(RawDim):
    """Ngưỡng NGUY KỊCH (critical value) — vượt là phải báo động lâm sàng ngay.

    Tách khỏi dim_xet_nghiem vì không phải XN nào cũng có ngưỡng nguy kịch: bảng
    này thưa hơn, quan hệ 1-1 nhưng tuỳ chọn.
    """

    # PK, đồng thời FK -> dim_xet_nghiem.ma_dv_xn. LƯU Ý tên cột LỆCH giữa 2 bảng
    # (`ma_xn` vs `ma_dv_xn`) — giữ nguyên theo spec partner, join phải viết tay.
    ma_xn: str | int
    critical_low: float | int | str | None   # decimal(18,4)
    critical_high: float | int | str | None
    don_vi: str | None                       # lặp lại đơn vị để đối chiếu với dim_xet_nghiem


class DimNhomDvCdha(RawDim):
    ma_nhom_dv_cdha: str | int               # Mã nhóm CĐHA (PK), vd MOD_CT
    ten_nhom_dv_cdha: str                    # CT / MRI / X-quang


class DimDichVuCdha(RawDim):
    ma_dv_cdha: str | int                    # Mã dịch vụ CĐHA (PK), vd CT_SO_NAO
    ten_dv_cdha: str                         # vd CT sọ não không cản quang
    # -> dim_nhom_dv_cdha.ma_nhom_dv_cdha. LẠI LỆCH TÊN: spec gọi cột này là
    # `ma_modality` còn bảng nhóm gọi PK là `ma_nhom_dv_cdha` (cùng giá trị MOD_CT).
    ma_modality: str | int
    tat_tieu_chuan_phut: int | str | None    # TAT tiêu chuẩn (phút), theo từng dịch vụ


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
    ma_trang_thai: str | int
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

    time_key: int | str                      # PK, HHMM (vd 1430)
    gio: int | str                           # 14
    phut: int | str                          # 30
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

    id_kq_xn: int | str                      # PK - khoá kết quả XN
    ma_benh_nhan: str | int                  # -> dim_benh_nhan
    # -> dim_xet_nghiem.ma_dv_xn. Spec ghi FK là "dim_dv_xet_nghiem" — KHÔNG có
    # bảng tên đó, bảng danh mục XN của ta tên `dim_xet_nghiem`. Cần partner xác nhận.
    ma_xn: str | int
    ma_bs_dieu_tri: str | int                # -> dim_nhan_vien (vai_tro = BS điều trị)
    # -> dim_phong_ban. Spec ghi FK là "dim_khoa" — ta KHÔNG có bảng dim_khoa, khoa
    # nằm trong dim_phong_ban. Cần partner xác nhận trước khi join.
    ma_khoa_cd: str | int
    ma_trang_thai_cls: str | int             # -> dim_trang_thai_cls (loai = XN)
    date_key_chi_dinh: int | str             # -> dim_date.ngay_key (YYYYMMDD)
    date_key_tra_kq: int | str | None        # NULL khi chưa trả kết quả

    # Degenerate dimension: mã nghiệp vụ nằm thẳng trên fact, không có bảng dim.
    ma_mau: str | int | None                 # mã mẫu / barcode
    ma_phieu_cd: str | int | None            # mã phiếu chỉ định

    # Kết quả: một chỉ số có thể định lượng (gia_tri_so) HOẶC định tính
    # (gia_tri_text = "Dương tính"), nên cả hai đều nullable — đừng giả định
    # gia_tri_so luôn có.
    gia_tri_so: float | int | str | None
    gia_tri_text: str | None
    don_vi: str | None

    # Ngưỡng COPY vào fact lúc trả KQ (snapshot), CỐ Ý không join lại dim: dim đổi
    # ngưỡng về sau thì kết quả cũ vẫn phải giữ ngưỡng tại thời điểm đó.
    ref_low: float | int | str | None        # từ dim_xet_nghiem
    ref_high: float | int | str | None
    critical_low: float | int | str | None   # từ dim_nguong_critical
    critical_high: float | int | str | None

    is_critical: bool | int | None           # ETL: ưu tiên cờ máy, không có thì so ngưỡng
    is_abnormal: bool | int | None           # ngoài khoảng ref_low..ref_high

    t_chi_dinh: str | None
    t_lay_mau: str | None                    # t0 — MỐC BẮT ĐẦU TAT của XN
    t_thuc_hien: str | None
    t_tra_kq: str | None                     # mốc kết thúc TAT
    # Bên gửi tính sẵn = DATEDIFF(MI, t_lay_mau, t_tra_kq). Nhận nguyên, KHÔNG tự
    # tính lại — nhưng nên đối chiếu định kỳ với hiệu 2 mốc để bắt lệch.
    tat_phut: int | str | None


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

    id_cdha: int | str                       # PK - khoá ca CĐHA
    ma_benh_nhan: str | int                  # -> dim_benh_nhan
    ma_dv_cdha: str | int                    # -> dim_dich_vu_cdha
    ma_modality: str | int                   # -> dim_nhom_dv_cdha.ma_nhom_dv_cdha
    ma_bs_doc: str | int                     # -> dim_nhan_vien (vai_tro = BS đọc)
    ma_khoa_cd: str | int                    # -> dim_phong_ban (spec ghi "dim_khoa")
    ma_trang_thai: str | int                 # -> dim_trang_thai_cls (loai = CĐHA)
    date_key_chi_dinh: int | str             # -> dim_date.ngay_key
    date_key_tra_kq: int | str | None
    ma_phieu_cd: str | int | None
    accession_number: str | None             # Accession DICOM — degenerate

    t_chi_dinh: str | None
    t_thuc_hien: str | None
    t_tra_kq: str | None
    tat_phut: int | str | None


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

    date_key: int | str                      # -> dim_date.ngay_key (YYYYMMDD)
    time_key: int | str                      # -> dim_time (HHMM, vd 1400)
    dung_luong_da_dung_gb: float | int | str | None
    tong_dung_luong_gb: float | int | str | None
    # Tỷ lệ %, bên gửi tính sẵn = da_dung / tong * 100. Nhận nguyên để khớp con số
    # trên dashboard giám sát của họ, không tự tính lại.
    ty_le_su_dung: float | int | str | None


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
# có dữ liệu, PM đã bỏ. Cũng KHÔNG có bảng vật tư — cái đó thuộc M07 kho, không
# nằm trong fact phẫu thuật (nên `dim_dvt` dưới đây hiện chưa fact nào trỏ tới).


class DimPhongMo(RawDim):
    ma_phong_mo: str | int                   # PK, vd OR_01
    ten_phong_mo: str                        # vd Phòng mổ 01


class DimDichVuPhauThuat(RawDim):
    """Danh mục dịch vụ phẫu thuật — bảng raw tên `dim_dich_vu` (KHÔNG có hậu tố).

    ⚠️ Tên bảng trống nghĩa: đã có `dim_dich_vu_cdha` bên CLS, nên `dim_dich_vu`
    trơn dễ bị hiểu nhầm là danh mục dịch vụ dùng chung. Giữ nguyên vì mockgen của
    partner đã ghi raw dưới tên đó; muốn đổi thành `dim_dv_phau_thuat` thì phải
    đổi cả hai bên cùng lúc.
    """

    ma_dv_phau_thuat: str | int              # PK, vd DV_PT01
    ten_dv_phau_thuat: str
    # Thời gian mổ TIÊU CHUẨN (phút) — là NGƯỠNG cam kết, không phải số đo. Thời
    # gian thực tế = time_ket_thuc − time_bat_dau trên fact, so với số này để biết
    # ca có kéo dài quá mức không. Cùng vai trò với tat_tieu_chuan_phut bên CLS.
    time_tieu_chuan_phau_thuat: int | str | None


class DimTrangThaiPhongMo(RawDim):
    ma_trang_thai_phong_mo: int | str        # PK: 1 Vệ sinh · 2 Sẵn sàng · 3 Đang mổ
    ten_trang_thai_phong_mo: str


class DimDvt(RawDim):
    """Đơn vị tính (Cái / Bộ / Chiếc).

    HIỆN CHƯA CÓ FACT NÀO TRỎ TỚI: nó phục vụ vật tư phẫu thuật, mà vật tư thuộc
    M07 (kho) chứ không nằm trong `fact_phau_thuat`. Khai để nạp được trọn bộ
    mockgen; khi M07 lên thì bảng này đã sẵn ở silver.
    """

    dvt_ma: str | int                        # PK, vd DVT01
    dvt_ten: str


class DimTaiBien(RawDim):
    """Phân loại tai biến. Mã 0 = "Không" — tức MỌI ca đều có giá trị, không NULL.

    Vì thế tỷ lệ tai biến phải đếm `ma_tt_tai_bien <> 0`, KHÔNG phải `IS NOT NULL`.
    """

    ma_tt_tai_bien: int | str                # PK: 0 Không · 1 do PT · 2 do GM · 3 do thủ thuật
    mo_ta_tt_tai_bien: str


class DimTuVong(RawDim):
    """Phân loại tử vong. Cũng dùng mã 0 = "Không" như dim_tai_bien — đếm `<> 0`."""

    ma_tinh_trang_tv: int | str              # PK: 0 Không · 1 trên bàn mổ · 2 sau 24 giờ
    mo_ta_tinh_trang_tv: str


class FactPhauThuat(RawDim):
    """GRAIN = 1 ca phẫu thuật.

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

    ca_phau_thuat_id: str | int              # PK, vd PT20260727-001
    benh_nhan_ma: str | int                  # -> dim_benh_nhan.ma_benh_nhan
    benh_nhan_ten: str
    ma_phong_ban: str | int                  # -> dim_phong_ban
    ma_phong_mo: str | int                   # -> dim_phong_mo
    ma_dich_vu: str | int                    # -> dim_dich_vu.ma_dv_phau_thuat (lệch tên)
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
    time_tieu_chuan_phau_thuat: int | str | None

    ma_trang_thai_phong_mo: int | str | None  # -> dim_trang_thai_phong_mo

    # Kíp mổ & kíp mê — tất cả -> dim_nhan_vien.ma_nhan_vien
    bac_si_pt: str | int
    phu_mo_1: str | int | None
    phu_mo_2: str | int | None
    bac_si_gay_me: str | int
    phu_me_1: str | int | None
    phu_me_2: str | int | None
    dieu_duong: str | int | None

    ma_tt_tai_bien: int | str | None         # -> dim_tai_bien (0 = không)
    ma_tinh_trang_tv: int | str | None       # -> dim_tu_vong (0 = không)
    ngay_key: int | str                      # -> dim_date.ngay_key (YYYYMMDD)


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
    "dim_tai_bien": DimTaiBien,
    "dim_tu_vong": DimTuVong,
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
}

# Endpoint ingest phục vụ cả hai nhóm — tách dict ra chỉ để biết bảng nào là
# dim, bảng nào là fact khi cần liệt kê.
INGEST_TABLES: dict[str, type[RawDim]] = {**DIM_TABLES, **FACT_TABLES}


def table_fields(model: type[RawDim]) -> list[str]:
    return list(model.model_fields.keys())
