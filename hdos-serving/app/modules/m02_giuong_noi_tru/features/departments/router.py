"""HTTP /departments."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import DepartmentsRepository
from .service import DepartmentsService

router = APIRouter()
get_service = service_provider(DepartmentsRepository, DepartmentsService)


@router.get("/departments", response_model=list[schemas.DepartmentWithBedMap])
def departments(
    name: str | None = Query(None, description="Lọc theo tên khoa (khớp một phần)"),
    svc: DepartmentsService = Depends(get_service),
):
    """Heatmap giường theo khoa — số giường & số đang dùng là THẬT, `bed_map` là
    dựng lại theo tỉ lệ (xem docstring service)."""
    return svc.departments(name)
