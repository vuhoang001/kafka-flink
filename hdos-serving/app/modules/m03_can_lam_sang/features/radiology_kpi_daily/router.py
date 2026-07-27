"""HTTP /radiology/kpi-daily."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import RadiologyKpiDailyRepository
from .service import RadiologyKpiDailyService

router = APIRouter()
get_service = service_provider(RadiologyKpiDailyRepository, RadiologyKpiDailyService)


# KHÔNG exclude_none — `phut_tra_kq_tb` NULL là dữ liệu thật: ngày đó không ca nào
# trả kết quả, khác hẳn "không có cột này". Bỏ trường đi thì FE không phân biệt được.
@router.get("/radiology/kpi-daily", response_model=list[schemas.RadiologyKpiDaily])
def radiology_kpi_daily(
    limit: int = Query(30, ge=1, le=365, description="Số ngày gần nhất"),
    svc: RadiologyKpiDailyService = Depends(get_service),
):
    """Số ca CĐHA + thời gian trả kết quả (PHÚT) theo ngày — gold mart thật."""
    return svc.daily(limit)
