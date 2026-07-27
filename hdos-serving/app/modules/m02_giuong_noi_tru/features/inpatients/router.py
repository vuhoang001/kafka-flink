"""HTTP /inpatients."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import InpatientsRepository
from .service import InpatientsService

router = APIRouter()
get_service = service_provider(InpatientsRepository, InpatientsService)


@router.get("/inpatients", response_model=list[schemas.InpatientRow])
def inpatients(
    khoa: str | None = Query(None, description="Lọc theo tên khoa (khớp đúng, không phân biệt hoa/thường)"),
    trang_thai: str | None = Query(None, description="Lọc theo trạng thái điều trị (khớp đúng)"),
    nguy_kich: bool | None = Query(None, description="Chỉ ca nguy kịch (true) / không nguy kịch (false)"),
    tu_ngay: str | None = Query(None, description="Nhập viện TỪ ngày (YYYY-MM-DD, tính cả ngày này)"),
    den_ngay: str | None = Query(None, description="Nhập viện ĐẾN ngày (YYYY-MM-DD, tính cả ngày này)"),
    svc: InpatientsService = Depends(get_service),
):
    """Danh sách BN nội trú (từ `fact_dieu_tri` silver), lọc theo khoa / trạng thái /
    cờ nguy kịch / khoảng ngày nhập viện. Không truyền filter nào ⇒ trả toàn bộ."""
    return svc.inpatients(
        khoa=khoa, trang_thai=trang_thai, nguy_kich=nguy_kich,
        tu_ngay=tu_ngay, den_ngay=den_ngay,
    )
