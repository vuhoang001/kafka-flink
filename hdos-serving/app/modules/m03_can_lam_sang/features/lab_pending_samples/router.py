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
    tu_ngay: str | None = Query(
        None, description="Từ ngày chỉ định (YYYY-MM-DD). Bỏ trống = không chặn đầu dưới"),
    den_ngay: str | None = Query(
        None, description="Đến ngày chỉ định (YYYY-MM-DD). Bỏ trống = không chặn đầu trên"),
    nhom: str | None = Query(
        None, description="Tên nhóm XN (khớp đúng): Huyết học / Sinh hóa / Vi sinh"),
    trang_thai: str | None = Query(
        None, description="Tên trạng thái XN (khớp đúng): Đã lấy mẫu / Đang thực hiện"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    svc: PendingSamplesService = Depends(get_service),
):
    """Chi tiết mẫu ĐANG XỬ LÝ (đã lấy mẫu, chưa trả kết quả) — drill-down của card
    "Mẫu đang xử lý". Lọc theo KHOẢNG ngày chỉ định / nhóm XN / trạng thái XN.

    KHOẢNG NGÀY thay cho tham số `ngay` một-ngày cũ (đổi 04/08/2026 theo yêu cầu):
    xem một ngày thì truyền tu_ngay = den_ngay. Hai đầu ĐỘC LẬP — truyền mỗi
    `tu_ngay` là "từ ngày đó tới nay", truyền mỗi `den_ngay` là "tất cả tới ngày đó".
    """
    return svc.pending_samples(
        tu_ngay=tu_ngay, den_ngay=den_ngay, nhom=nhom, trang_thai=trang_thai,
        page=page, page_size=page_size,
    )
