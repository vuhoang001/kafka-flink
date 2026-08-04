"""Contract /revenue/breakdown (riêng nghiệp vụ này)."""

from pydantic import Field

from ...common.schemas import ApiModel


class DoiTuongRow(ApiModel):
    """Một đối tượng thanh toán trên biểu đồ cơ cấu doanh thu.

    Bốn cột tiền tách sẵn (`bhyt_tra` · `bh_tu_tra` · `bncct` · `bntt`) vì biểu đồ
    tròn trả lời "ai đóng góp bao nhiêu doanh thu", còn bốn cột này trả lời "trong
    đó bao nhiêu là tiền bảo hiểm" — hai câu hỏi khác nhau trên cùng một tập dữ
    liệu, và tách ở đây thì front-end không phải gọi thêm endpoint.

    ⚠️ `bhyt_tra` CHỈ LÀ QUỸ BHYT (tách 03/08/2026). Trước đó nó gộp cả bảo hiểm tư
    nhân, nên cột "Phần BHYT" ở drawer doanh thu theo ngày lớn hơn hẳn miếng BHYT
    của chính biểu đồ này — hai widget cạnh nhau nói hai con số.

    `ty_le_pct` để None khi kỳ CHƯA CÓ ĐỒNG NÀO: 0% là khẳng định về cơ cấu, None
    là "chưa có gì để chia".
    """

    doi_tuong_key: int
    ten_doi_tuong: str
    nhom: str | None = None            # Có BH | Không BH
    doanh_thu: float = 0
    ty_le_pct: float | None = None
    bhyt_tra: float = 0                # QUỸ BHYT chi trả
    bh_tu_tra: float = 0               # BẢO HIỂM TƯ NHÂN chi trả
    bncct: float = 0                   # bệnh nhân cùng chi trả
    bntt: float = 0                    # bệnh nhân tự trả
    so_dong: int = 0


class NhomRow(ApiModel):
    nhom: str
    doanh_thu: float = 0
    ty_le_pct: float | None = None
    so_dong: int = 0


class BreakdownResponse(ApiModel):
    ky: str = "ngay"                   # ngay | thang
    tu: str | None = None
    den: str | None = None
    nhan: str | None = None            # 'ngày 27/07' | 'tháng 07/2026 (lũy kế tới 27/07)'
    tong: float = 0
    tong_nhan: str | None = None
    items: list[DoiTuongRow] = Field(default_factory=list)
    theo_nhom: list[NhomRow] = Field(default_factory=list)
