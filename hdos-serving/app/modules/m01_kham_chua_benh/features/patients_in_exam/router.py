"""HTTP /patients-in-exam."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import PatientsInExamRepository
from .service import PatientsInExamService

router = APIRouter()
get_service = service_provider(PatientsInExamRepository, PatientsInExamService)


@router.get("/patients-in-exam", response_model=schemas.PatientsInExamPage)
def patients_in_exam(
    page: int = Query(1, ge=1, description="Trang hiện tại (1-based)"),
    page_size: int = Query(20, ge=1, le=100, description="Số dòng mỗi trang"),
    trang_thai: int | None = Query(
        None, ge=1, le=3,
        description="Lọc trạng thái khám: 1 Đang chờ · 2 Đang khám · 3 Đã khám. "
                    "Bỏ trống = tất cả lượt có trạng thái."),
    q: str | None = Query(
        None, description="Tìm theo tên hoặc mã bệnh nhân (khớp một phần, không phân biệt hoa thường)"),
    ngay: str | None = Query(
        None, description="Lọc theo ngày đăng ký khám (YYYY-MM-DD). Bỏ trống = ngày hôm nay."),
    svc: PatientsInExamService = Depends(get_service),
):
    """Danh sách lượt khám có phân trang — drill-down card "Tổng lượt khám"."""
    return svc.patients_in_exam(page, page_size, trang_thai, q, ngay)
