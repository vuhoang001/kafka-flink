"""HTTP /lab/tat."""

from fastapi import APIRouter, Depends

from ...dependencies import service_provider
from . import schemas
from .repository import LabTatRepository
from .service import LabTatService

router = APIRouter()
get_service = service_provider(LabTatRepository, LabTatService)


# KHÔNG exclude_none: `ok: null` và `tat_tieu_chuan_phut: null` là dữ liệu THẬT
# ("chưa có ngưỡng để so"). Cắt key đi thì FE không phân biệt được với "đạt".
@router.get("/lab/tat", response_model=list[schemas.TatByGroup])
def tat(svc: LabTatService = Depends(get_service)):
    """TAT theo nhóm xét nghiệm (phút) — thực tế vs tiêu chuẩn, tại ngày báo cáo."""
    return svc.tat()
