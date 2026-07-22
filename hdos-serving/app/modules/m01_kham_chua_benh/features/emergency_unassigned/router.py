"""HTTP /emergency-unassigned."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import EmergencyUnassignedRepository
from .service import EmergencyUnassignedService

router = APIRouter()
get_service = service_provider(EmergencyUnassignedRepository, EmergencyUnassignedService)


@router.get("/emergency-unassigned", response_model=schemas.EmergencyUnassignedPage)
def emergency_unassigned(
    page: int = Query(1, ge=1, description="Trang hiện tại (1-based)"),
    page_size: int = Query(20, ge=1, le=100, description="Số dòng mỗi trang"),
    q: str | None = Query(
        None, description="Tìm theo tên hoặc mã bệnh nhân (khớp một phần, không phân biệt hoa thường)"),
    svc: EmergencyUnassignedService = Depends(get_service),
):
    """Danh sách ca cấp cứu CHƯA phân công bác sĩ (is_ca_cap_cuu=true, is_phan_cong_kcb=false),
    lọc theo tên + phân trang."""
    return svc.emergency_unassigned(page, page_size, q)
