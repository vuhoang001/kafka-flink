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
}

# Endpoint ingest phục vụ cả hai nhóm — tách dict ra chỉ để biết bảng nào là
# dim, bảng nào là fact khi cần liệt kê.
INGEST_TABLES: dict[str, type[RawDim]] = {**DIM_TABLES, **FACT_TABLES}


def table_fields(model: type[RawDim]) -> list[str]:
    return list(model.model_fields.keys())
