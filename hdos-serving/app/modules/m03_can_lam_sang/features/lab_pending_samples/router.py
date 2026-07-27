"""HTTP /lab/pending-samples."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import PendingSamplesRepository
from .service import PendingSamplesService

router = APIRouter()
get_service = service_provider(PendingSamplesRepository, PendingSamplesService)


@router.get("/lab/pending-samples", response_model=schemas.PendingSamplesPage)
def pending_samples(
    ngay: str | None = Query(
        None, description="Ngày chỉ định (YYYY-MM-DD). Bỏ trống = ngày báo cáo mới nhất"),
    nhom: str | None = Query(
        None, description="Tên nhóm XN (khớp đúng): Huyết học / Sinh hóa / Vi sinh"),
    trang_thai: str | None = Query(
        None, description="Tên trạng thái XN (khớp đúng): Đã lấy mẫu / Đang thực hiện"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    svc: PendingSamplesService = Depends(get_service),
):
    """Chi tiết mẫu ĐANG XỬ LÝ (đã lấy mẫu, chưa trả kết quả) — drill-down của card
    "Mẫu đang xử lý". Lọc theo ngày chỉ định / nhóm XN / trạng thái XN."""
    return svc.pending_samples(
        ngay=ngay, nhom=nhom, trang_thai=trang_thai, page=page, page_size=page_size,
    )
