"""HTTP /revenue/detail."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import RevenueDetailRepository
from .service import RevenueDetailService

router = APIRouter()
get_service = service_provider(RevenueDetailRepository, RevenueDetailService)


@router.get("/revenue/detail", response_model=schemas.RevenueDetailPage,
            response_model_exclude_none=True)
def revenue_detail(
    ky: str | None = Query(None, description="ngay (mặc định) | thang — khớp card vừa bấm"),
    doi_tuong_key: int | None = Query(None, description="Lọc đối tượng thanh toán (1..4)"),
    ma_phong_ban: str | None = Query(None, description="Lọc khoa, vd PB005"),
    loai_phieu: str | None = Query(
        None, description="Thu tiền | Tạm ứng | Hoàn ứng | Miễn giảm"),
    chi_doanh_thu: bool | None = Query(
        None, description="Mặc định true — chỉ dòng ghi nhận doanh thu"),
    ngay: str | None = Query(
        None, description="Chỉ khi ky=ngay — YYYY-MM-DD; bỏ trống = hôm nay"),
    thang: str | None = Query(
        None, description="Chỉ khi ky=thang — YYYY-MM; bỏ trống = tháng hiện tại"),
    limit: int | None = Query(None, description="Cỡ trang (mặc định 20, tối đa 200)"),
    offset: int | None = Query(None, description="Vị trí bắt đầu của trang"),
    svc: RevenueDetailService = Depends(get_service),
):
    """Modal danh sách phiếu thu — mở ra khi bấm card doanh thu (ngày hoặc tháng).

    Grain là DÒNG DỊCH VỤ trên phiếu, không phải phiếu: `total` là số dòng, còn
    `tong_hop.so_phieu` mới là số phiếu (DISTINCT). Hai con số khác nhau một cách
    có chủ ý.

    `chi_doanh_thu` mặc định BẬT để tổng của modal bằng đúng con số trên card vừa
    bấm. Tắt nó thì thấy cả tạm ứng / hoàn ứng / miễn giảm — và nhãn nói rõ là
    tổng đã khác card.

    KỲ ĐỔI ĐƯỢC bằng `ngay` (khi `ky=ngay`) hoặc `thang` (khi `ky=thang`); bỏ trống
    thì giữ nguyên kỳ của card. HAI THAM SỐ RIÊNG chứ không một tham số "mốc" đa
    dạng thức: `ngay` ghép vào `DATE '…'` nên bắt buộc đủ ngày, `thang` so với
    `yyyy-MM` nên bắt buộc không có ngày. Sai định dạng ⇒ **400**.

    THÁNG LUÔN CHẶN TRÊN BẰNG `min(cuối tháng, hôm nay)`: tháng đang chạy ra lũy kế
    tới hôm nay (đúng như card), tháng đã đóng sổ ra cả tháng, tháng tương lai ra
    rỗng. Chọn tháng tương lai KHÔNG phải lỗi — chưa tới thì chưa có đồng nào.

    `khoang` trả kèm ngày đầu–cuối CÓ DỮ LIỆU của bảng, để giao diện chặn hai đầu ô
    chọn ngày thay vì cho chọn 2019 rồi ra bảng trắng không rõ nguyên nhân.
    """
    return svc.detail(ky, doi_tuong_key, ma_phong_ban, loai_phieu, chi_doanh_thu,
                      ngay, thang, limit, offset)
