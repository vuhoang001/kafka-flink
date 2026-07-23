"""HTTP /los-by-department."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import LosByDepartmentRepository
from .service import LosByDepartmentService

router = APIRouter()
get_service = service_provider(LosByDepartmentRepository, LosByDepartmentService)


@router.get("/los-by-department", response_model=list[schemas.LosRow])
def los_by_department(
    dept: str | None = Query(None, description="Lọc theo tên khoa (khớp một phần)"),
    inpatient_only: bool = Query(True, description="Chỉ khoa nội trú (so_giuong > 0)"),
    min_cases: int = Query(0, ge=0, description="Bỏ khoa có ít hơn N đợt điều trị"),
    svc: LosByDepartmentService = Depends(get_service),
):
    """LOS trung bình theo khoa — gold mart thật.

    inpatient_only MẶC ĐỊNH true và nên để nguyên: khoa ngoại trú ('Khoa khám
    bệnh' 40,459 đợt LOS 0 ngày) sẽ kéo mọi biểu đồ về 0 nếu để lẫn vào.
    """
    return svc.los_by_department(dept, inpatient_only, min_cases)
