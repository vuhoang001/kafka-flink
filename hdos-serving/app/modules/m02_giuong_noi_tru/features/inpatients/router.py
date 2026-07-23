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
    dept: str | None = Query(None, description="Lọc theo khoa (khớp chính xác)"),
    status: str | None = Query(None, description="CRITICAL / SEPSIS / OK / DISCHARGE"),
    svc: InpatientsService = Depends(get_service),
):
    """Danh sách BN nội trú — Critical & Sepsis. MOCK (xem service)."""
    return svc.inpatients(dept, status)


@router.get("/inpatients/{mrn}", response_model=schemas.InpatientRow)
def inpatient_detail(mrn: str, svc: InpatientsService = Depends(get_service)):
    """Chi tiết một BN nội trú theo mã hồ sơ."""
    return svc.detail(mrn)
