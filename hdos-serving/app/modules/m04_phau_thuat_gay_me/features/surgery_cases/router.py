"""HTTP /surgeries."""

from datetime import date
from enum import Enum

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import LOC_TAI_BIEN, LOC_TAT_CA, LOC_TU_VONG, SurgeryCasesRepository
from .service import SurgeryCasesService

router = APIRouter()
get_service = service_provider(SurgeryCasesRepository, SurgeryCasesService)


class LoaiCa(str, Enum):
    """Ba bộ lọc spec yêu cầu. Enum chứ không str tự do: giá trị lạ phải bị 422 ở
    biên, không được lặng lẽ rơi về "tất cả" — một bảng tai biến hiện nhầm toàn bộ
    ca mổ là thứ không ai soi ra bằng mắt."""

    tat_ca = LOC_TAT_CA
    tai_bien = LOC_TAI_BIEN
    tu_vong = LOC_TU_VONG


@router.get("/surgeries", response_model=schemas.SurgeryCases)
def surgeries(
    loai: LoaiCa = Query(LoaiCa.tat_ca, description="tat_ca | tai_bien | tu_vong"),
    tu_ngay: date | None = Query(None, description="Lọc từ ngày (YYYY-MM-DD)"),
    den_ngay: date | None = Query(None, description="Lọc tới ngày (YYYY-MM-DD)"),
    limit: int = Query(200, ge=1, le=500, description="Số dòng tối đa"),
    svc: SurgeryCasesService = Depends(get_service),
):
    """Danh sách ca mổ — số THẬT từ silver.

    Không truyền khoảng ngày thì lấy đúng NGÀY BÁO CÁO (ngày có ca mổ mới nhất).
    `loai=tai_bien` / `tu_vong` là hai drill-down của card cùng tên.
    """
    return svc.cases(
        loai.value, limit,
        tu_ngay.isoformat() if tu_ngay else None,
        den_ngay.isoformat() if den_ngay else None,
    )
