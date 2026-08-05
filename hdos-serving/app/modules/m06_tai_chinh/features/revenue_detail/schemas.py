"""Contract /revenue/detail (riêng nghiệp vụ này)."""

from pydantic import Field

from ...common.schemas import ApiModel


class PhieuThuRow(ApiModel):
    """Một DÒNG DỊCH VỤ trên phiếu thu — KHÔNG phải một phiếu.

    Nhiều dòng chung một `so_phieu` là chuyện thường (một phiếu nhiều dịch vụ), nên
    đếm số dòng KHÔNG bằng đếm số phiếu. Dải tổng hợp của drawer trả cả hai con số
    để không ai phải đoán.
    """

    id_thu_ngan: str
    so_phieu: str | None = None
    loai_phieu: str | None = None      # Thu tiền | Tạm ứng | Hoàn ứng | Miễn giảm
    la_doanh_thu: bool = False
    ngay: str | None = None            # '2026-07-27'
    gio: str | None = None             # '11:00'
    ma_benh_nhan: str | None = None
    ten_benh_nhan: str | None = None
    ma_phong_ban: str | None = None
    ten_phong_ban: str | None = None
    ma_dich_vu: str | None = None      # NULL với phiếu tạm ứng / hoàn ứng
    ten_dich_vu: str | None = None
    loai_dich_vu: str | None = None
    doi_tuong_key: int | None = None
    ten_doi_tuong: str | None = None
    luot_dieu_tri_id: int | None = None   # NULL = ngoại trú
    thanh_tien: float = 0
    bhyt_tra: float = 0                # QUỸ BHYT chi trả
    bh_tu_tra: float = 0               # BẢO HIỂM TƯ NHÂN chi trả (tách 03/08/2026)
    bn_tra: float = 0
    bncct: float = 0
    bntt: float = 0


class TongHop(ApiModel):
    so_phieu: int = 0                  # DISTINCT số phiếu, khác số dòng
    so_benh_nhan: int = 0
    tong_tien: float = 0
    tong_tien_nhan: str | None = None
    tong_bhyt: float = 0               # quỹ BHYT
    tong_bh_tu: float = 0              # bảo hiểm tư nhân
    tong_bn: float = 0


class KhoaOption(ApiModel):
    ma_phong_ban: str
    ten_phong_ban: str | None = None
    so_dong: int = 0                   # số dòng của khoa trong KỲ, không phải toàn viện


class DoiTuongOption(ApiModel):
    doi_tuong_key: int
    ten_doi_tuong: str | None = None
    so_dong: int = 0


class TuyChonLoc(ApiModel):
    """Danh mục cho hai ô lọc của drawer.

    RÚT TỪ KỲ ĐANG XEM, không phải từ dim đầy đủ — mọi lựa chọn ở đây đều ra ít
    nhất một dòng. Xem `RevenueDetailRepository.tuy_chon_loc()` về lý do, và về
    việc `loai_phieu` CỐ Ý không có danh mục.

    Danh mục KHÔNG đổi theo bộ lọc đang bật: chọn một khoa xong mà dropdown chỉ
    còn khoa đó thì không còn đường quay lại.
    """

    khoa: list[KhoaOption] = Field(default_factory=list)
    doi_tuong: list[DoiTuongOption] = Field(default_factory=list)


class KhoangDuLieu(ApiModel):
    """Ngày đầu–cuối CÓ DỮ LIỆU của `fact_thu_ngan` — để chặn hai đầu ô chọn ngày.

    KHÔNG phải khoảng có doanh thu, và KHÔNG nói gì về những ngày rỗng nằm giữa:
    chủ nhật / nghỉ lễ / ingest lỡ nhịp đều là thông tin thật, chặn nốt chúng là
    giấu mất sự thật đó.
    """

    tu: str | None = None              # '2026-07-01'
    den: str | None = None             # '2026-08-04'


class RevenueDetailPage(ApiModel):
    items: list[PhieuThuRow] = Field(default_factory=list)
    total: int = 0                     # TỔNG DÒNG khớp bộ lọc, không phải len(items)
    limit: int = 20
    offset: int = 0
    ky: str = "ngay"
    tu: str | None = None
    den: str | None = None
    nhan: str | None = None
    chi_doanh_thu: bool = True
    doi_tuong_key: int | None = None   # bộ lọc đang bật
    ma_phong_ban: str | None = None
    loai_phieu: str | None = None
    # Kỳ ĐANG XEM, echo lại để giao diện đặt đúng giá trị cho ô chọn thời gian.
    # Chỉ một trong hai có giá trị, theo `ky`.
    ngay: str | None = None            # '2026-08-04', khi ky='ngay'
    thang: str | None = None           # '2026-08',    khi ky='thang'
    tong_hop: TongHop = Field(default_factory=TongHop)
    tuy_chon: TuyChonLoc = Field(default_factory=TuyChonLoc)
    khoang: KhoangDuLieu = Field(default_factory=KhoangDuLieu)
