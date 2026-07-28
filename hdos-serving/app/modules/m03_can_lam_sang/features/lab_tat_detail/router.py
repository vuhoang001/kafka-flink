"""HTTP /lab/tat-detail."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import TatDetailRepository
from .service import TatDetailService

router = APIRouter()
get_service = service_provider(TatDetailRepository, TatDetailService)


@router.get("/lab/tat-detail", response_model=schemas.TatDetailPage)
def tat_detail(
    nhom: str | None = Query(
        None, description="Tên nhóm XN (khớp đúng): Huyết học / Sinh hóa / Vi sinh"),
    trang_thai: str | None = Query(
        None,
        description="Trạng thái TAT so với ngưỡng nhóm: Quá chuẩn / Đạt chuẩn / "
                    "Chưa có chuẩn. KHÔNG phải trạng thái quy trình của HIS — mọi "
                    "ca ở đây đều đã trả kết quả. Danh mục thực tế xem "
                    "`trang_thai_options` trong response."),
    ngay: str | None = Query(
        None, description="Ngày TRẢ kết quả (YYYY-MM-DD). Bỏ trống = ngày báo cáo mới nhất"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    svc: TatDetailService = Depends(get_service),
):
    """Từng ca đã trả kết quả kèm TAT của ca đó — drill-down 2 card "TAT ... TB".
    Ca chậm nhất lên đầu, vì đó là ca kéo con số trung bình trên card lên."""
    return svc.tat_detail(nhom=nhom, trang_thai=trang_thai, ngay=ngay,
                          page=page, page_size=page_size)
