"""HTTP /kpis/detail."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import KpiDetailRepository
from .service import KpiDetailService

router = APIRouter()
get_service = service_provider(KpiDetailRepository, KpiDetailService)


@router.get("/kpis/detail", response_model=schemas.KpiDetailPage,
            response_model_exclude_none=True)
def kpi_detail(
    card: str = Query("doanh_thu_ngay",
                      description="doanh_thu_ngay · doanh_thu_thang · sai_lech_rpa "
                                  "· doi_soat_bhyt (khớp trường `card` của /kpis)"),
    ma_phong_ban: str | None = Query(None, description="Lọc khoa — áp cho MỌI card"),
    doi_tuong_key: int | None = Query(
        None, description="Chỉ 2 card doanh thu — đối tượng thanh toán (1..4)"),
    loai_phieu: str | None = Query(
        None, description="Chỉ 2 card doanh thu — Thu tiền/Tạm ứng/Hoàn ứng/Miễn giảm"),
    ket_qua: str | None = Query(
        None, description="Chỉ card doi_soat_bhyt — chap_nhan | tu_choi"),
    q: str | None = Query(
        None, description="Chỉ 2 card hồ sơ (sai_lech_rpa · doi_soat_bhyt) — tìm "
                          "theo mã hồ sơ / tên bệnh nhân / tên khoa / lỗi RPA"),
    ngay: str | None = Query(
        None, description="YYYY-MM-DD — doanh_thu_ngay (ngày thu) · sai_lech_rpa "
                          "(ngày đối soát). Bỏ trống = mốc mặc định của card"),
    thang: str | None = Query(
        None, description="YYYY-MM — doanh_thu_thang (tháng thu) · doi_soat_bhyt "
                          "(tháng nhận kết quả). Bỏ trống = mốc mặc định của card"),
    limit: int | None = Query(None, description="Cỡ trang (mặc định 20, tối đa 200)"),
    offset: int | None = Query(None, description="Vị trí bắt đầu của trang"),
    svc: KpiDetailService = Depends(get_service),
):
    """Drill-down của MỘT card KPI — danh sách đứng sau con số đó.

    MỘT CỬA CHO CẢ BỐN CARD. Front-end lấy `card` từ chính trường `card` mà
    `/kpis` trả về, không phải tự map theo vị trí — đổi thứ tự card thì drawer vẫn
    mở đúng bảng.

    | `card` | Trả về | Nguồn |
    |---|---|---|
    | `doanh_thu_ngay` | `phieu_thu[]` của NGÀY BÁO CÁO | uỷ quyền `/revenue/detail?ky=ngay` |
    | `doanh_thu_thang` | `phieu_thu[]` LŨY KẾ THÁNG | uỷ quyền `/revenue/detail?ky=thang` |
    | `sai_lech_rpa` | `ho_so[]` RPA rà ra lỗi | uỷ quyền `/billing-alerts` |
    | `doi_soat_bhyt` | `ho_so[]` ĐÃ CÓ KẾT QUẢ từ BHXH | truy vấn riêng |

    Ba card đầu UỶ QUYỀN cho nghiệp vụ đã có, không chép lại điều kiện lọc — nên
    số ở đây và số ở endpoint gốc không thể trôi khác nhau. Bốn endpoint kia vẫn
    sống và vẫn dùng được trực tiếp; endpoint này chỉ thêm một lối vào thống nhất.

    `doi_soat_bhyt` là card DUY NHẤT trước đây không mở được gì. Nó KHÔNG dùng lại
    `/insurance-claims`: bảng đó lọc hồ sơ CHƯA hoàn tất, còn card này tính trên hồ
    sơ ĐÃ CÓ KẾT QUẢ — hai tập gần như bù nhau. Danh sách sắp TỪ CHỐI LÊN ĐẦU, vì
    người mở drawer từ "93,3% chấp nhận" là đang đi tìm 6,7% còn lại.

    ⚠️ `gia_tri_card` luôn là con số TRÊN CARD (không kèm bộ lọc phụ), còn
    `tong_hop` cộng trên tập đang xem. Lọc một khoa thì hai số khác nhau, và đó là
    chủ ý — xem docstring `schemas.py`.

    `tuy_chon` trả kèm DANH MỤC cho các ô lọc của chính card đó (khoa · đối tượng
    thanh toán · kết quả BHXH · kỳ thời gian), rút từ tập của card nên không lựa
    chọn nào bấm vào ra bảng rỗng. Front-end KHÔNG tự dựng danh mục từ `items`:
    bảng phân trang nên trang 1 chỉ có 20 dòng, và những khoa nằm ở trang sau sẽ
    mất khỏi dropdown.

    BỘ LỌC THỜI GIAN — `ngay` cho 2 card theo ngày, `thang` cho 2 card theo tháng;
    bỏ trống thì giữ nguyên mốc mặc định của card. Sai định dạng ⇒ **400**.

    ⚠️ `gia_tri_card` KHÔNG đi theo kỳ người dùng chọn — nó luôn là con số của MỐC
    MẶC ĐỊNH (hôm nay · tháng này · ngày đối soát mới nhất · tháng có kết quả mới
    nhất). Xem tháng 06 thì `tong_hop` là của tháng 06 còn `gia_tri_card` vẫn là
    của tháng trên card. Cho nó chạy theo bộ lọc thì hai số luôn bằng nhau, kể cả
    khi card sai — mất sạch tác dụng đối chiếu.

    `card` sai ⇒ **400**, không lặng lẽ trả card mặc định: đây là tham số máy gọi
    máy, trả bừa danh sách của card khác thì người xem tưởng card mình bấm có ngần
    ấy dòng.
    """
    return svc.detail(card, ma_phong_ban, doi_tuong_key, loai_phieu, ket_qua, q,
                      ngay, thang, limit, offset)
