"""Contract /kpis/detail."""

from pydantic import Field

from ...common.schemas import ApiModel, HoSoBhytRow
from ..revenue_detail.schemas import PhieuThuRow


class KpiDetailPage(ApiModel):
    """Drill-down của MỘT card KPI.

    HAI MẢNG, MỖI LẦN CHỈ MỘT CÁI CÓ DỮ LIỆU — vì hai card doanh thu đứng trên hạt
    DÒNG PHIẾU THU, còn hai card BHYT đứng trên hạt HỒ SƠ. Nhồi chung một mảng thì
    ý nghĩa của mỗi cột đổi giữa các card mà không có gì báo; tách ra thì
    front-end buộc phải render đúng bảng cho đúng hạt. (Cùng lý do
    `m07/features/kpi_detail` tách `items` với `lo`.)

    ⚠️ `gia_tri_card` KHÁC `tong_hop`, và đó là chủ ý:

      * `gia_tri_card` — hỏi lại ĐÚNG CÂU MÀ CARD HỎI, không kèm bộ lọc phụ trong
        drawer. Nó LUÔN bằng con số hiện trên card KPI. Đây là thứ để đối chiếu:
        lấy tổng của chính danh sách rồi gọi là "giá trị card" thì hai số bằng
        nhau kể cả khi card sai — tự chứng minh mình đúng.
      * `tong_hop` — cộng trên tập ĐANG XEM (đã áp bộ lọc phụ). Bằng
        `gia_tri_card` khi chưa lọc gì, nhỏ hơn khi đã lọc.

    `don_vi_card` cho biết `gia_tri_card` là TIỀN (`đ`) hay TỶ LỆ (`%`) — hai card
    doanh thu và card RPA là tiền, card đối soát là phần trăm.

    `tuy_chon` — DANH MỤC CHO CÁC Ô LỌC, mỗi card một bộ khác nhau:

        doanh_thu_ngay / doanh_thu_thang  →  {khoa[], doi_tuong[], khoang{tu,den}}
        sai_lech_rpa                      →  {khoa[], ngay[]}
        doi_soat_bhyt                     →  {khoa[], ket_qua[], thang[]}

    BỘ LỌC THỜI GIAN CÓ HAI HÌNH DẠNG, theo mật độ dữ liệu — không phải tuỳ hứng:
      · doanh thu → `khoang{tu,den}`, tức HAI ĐẦU của một ô lịch. Thu ngân chạy
        hằng ngày nên gần như ngày nào cũng có dữ liệu; một danh sách vài trăm
        ngày thì không ai cuộn.
      · RPA / BHYT → `ngay[]` / `thang[]`, DANH SÁCH RỜI RẠC kèm số hồ sơ. RPA quét
        theo mẻ và cũng quét những ngày sạch bong, BHXH trả lời theo đợt — cho một
        ô lịch tự do thì người dùng bấm trúng ngày trống, ra bảng rỗng, rồi không
        biết là chưa chạy hay chạy mà không có gì.

    Mọi danh mục đều RÚT TỪ CHÍNH TẬP CỦA CARD (kỳ / ngày đối soát / tháng có kết
    quả), không phải từ dim đầy đủ — nên không lựa chọn nào bấm vào ra bảng rỗng.
    Và chúng KHÔNG đổi theo bộ lọc đang bật: chọn một khoa xong mà dropdown chỉ còn
    khoa đó thì không còn đường quay lại.

    `loc` là bộ lọc ĐANG BẬT (giá trị), `tuy_chon` là bộ lọc CÓ THỂ CHỌN (danh
    mục) — hai thứ khác nhau, đừng gộp.
    """

    card: str                                   # doanh_thu_ngay | doanh_thu_thang | …
    card_label: str
    moc: str | None = None                      # '2026-07-30' hoặc '2026-07'
    moc_label: str | None = None                # 'ngày 30/07' · 'tháng 07/2026'
    gia_tri_card: float | None = None
    don_vi_card: str | None = None              # 'đ' | '%'
    phieu_thu: list[PhieuThuRow] = Field(default_factory=list)   # 2 card doanh thu
    ho_so: list[HoSoBhytRow] = Field(default_factory=list)       # 2 card BHYT
    total: int = 0                              # TỔNG DÒNG khớp bộ lọc, không phải len()
    limit: int = 20
    offset: int = 0
    tong_hop: dict = Field(default_factory=dict)
    tuy_chon: dict = Field(default_factory=dict)
    loc: dict = Field(default_factory=dict)     # bộ lọc phụ đang bật
