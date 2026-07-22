"""HTTP /waiting-patients."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import WaitingPatientsRepository
from .service import WaitingPatientsService

router = APIRouter()
get_service = service_provider(WaitingPatientsRepository, WaitingPatientsService)


@router.get("/waiting-patients", response_model=schemas.ExamVisitsWithWaitPage)
def waiting_patients(
    page: int = Query(1, ge=1, description="Trang hiện tại (1-based)"),
    page_size: int = Query(20, ge=1, le=100, description="Số dòng mỗi trang"),
    trang_thai: int = Query(
        1, ge=1, le=3,
        description="Trạng thái khám: 1 Đang chờ · 2 Đang khám · 3 Đã khám. "
                    "Mặc định 1 (Đang chờ) — endpoint này phục vụ hàng đợi CHỜ KHÁM."),
    q: str | None = Query(
        None, description="Tìm theo tên hoặc mã bệnh nhân (khớp một phần, không phân biệt hoa thường)"),
    ngay: str | None = Query(
        None, description="Lọc theo ngày đăng ký khám (YYYY-MM-DD). Bỏ trống = HÔM NAY."),
    svc: WaitingPatientsService = Depends(get_service),
):
    """Hàng đợi CHỜ KHÁM (kèm so_phut_cho), phân trang — drill-down card "Chờ khám TB"."""
    return svc.waiting_patients(page, page_size, trang_thai, q, ngay)
