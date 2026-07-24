"""HTTP /inpatients."""

from fastapi import APIRouter, Depends

from ...dependencies import service_provider
from . import schemas
from .repository import InpatientsRepository
from .service import InpatientsService

router = APIRouter()
get_service = service_provider(InpatientsRepository, InpatientsService)


@router.get("/inpatients", response_model=list[schemas.InpatientRow])
def inpatients(svc: InpatientsService = Depends(get_service)):
    """Danh sách BN nội trú (từ `fact_dieu_tri` silver). Lọc theo tên làm ở FE."""
    return svc.inpatients()
