"""HTTP /radiology/orders-detail."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import RadiologyOrdersDetailRepository
from .service import RadiologyOrdersDetailService

router = APIRouter()
get_service = service_provider(RadiologyOrdersDetailRepository, RadiologyOrdersDetailService)


@router.get("/radiology/orders-detail", response_model=schemas.RadiologyOrdersDetailPage)
def radiology_orders_detail(
    loai: str = Query(
        schemas.LOAI_CHI_DINH,
        description=(
            "Card nguồn của drill-down: "
            "chi_dinh (Chỉ định CĐHA) / tat_ct (TAT CT thường) / hang_cho_ct (Hàng chờ CT)"
        ),
    ),
    ngay: str | None = Query(
        None,
        description=(
            "YYYY-MM-DD. Bỏ trống = ngày báo cáo mới nhất. "
            "Lọc theo ngày CHỈ ĐỊNH, riêng loai=tat_ct lọc theo ngày TRẢ KẾT QUẢ "
            "(đúng cột mà card tính theo)"
        ),
    ),
    nhom: str | None = Query(
        None,
        description=(
            "Tên nhóm DV CĐHA (khớp đúng): CT / MRI / X-quang. "
            "Bỏ qua với loai=tat_ct và hang_cho_ct — hai card đó chỉ tính CT"
        ),
    ),
    trang_thai: str | None = Query(
        None, description="Tên trạng thái CLS (khớp đúng): Đã chỉ định / Đang thực hiện / Trả kết quả"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    svc: RadiologyOrdersDetailService = Depends(get_service),
):
    """Chi tiết chỉ định CĐHA — drill-down của 3 card tab Chẩn đoán hình ảnh.

    Một endpoint cho cả ba vì chúng đọc cùng `fact_cdha` với cùng bộ lọc và cùng
    hình dạng dòng; chỉ khác điều kiện WHERE, và điều kiện đó phải khớp ĐÚNG card
    tương ứng (chi tiết trong `repository.py`).

    `loai` lạ được coi như `chi_dinh` thay vì trả 422: tham số này chỉ chọn góc nhìn,
    và một drawer mở ra với danh sách chỉ định vẫn dùng được, còn màn hình lỗi thì không.
    """
    return svc.orders_detail(
        loai=loai, ngay=ngay, nhom=nhom, trang_thai=trang_thai,
        page=page, page_size=page_size,
    )
