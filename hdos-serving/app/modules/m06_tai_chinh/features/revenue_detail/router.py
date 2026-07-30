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
    """
    return svc.detail(ky, doi_tuong_key, ma_phong_ban, loai_phieu, chi_doanh_thu,
                      limit, offset)
