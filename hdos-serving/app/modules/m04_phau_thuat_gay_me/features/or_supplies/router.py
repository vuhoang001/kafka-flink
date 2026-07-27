"""HTTP /supplies."""

from datetime import date

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import OrSuppliesRepository
from .service import OrSuppliesService

router = APIRouter()
get_service = service_provider(OrSuppliesRepository, OrSuppliesService)


@router.get("/supplies", response_model=schemas.OrSupplies)
def supplies(
    tu_ngay: date | None = Query(None, description="Lọc từ ngày (YYYY-MM-DD)"),
    den_ngay: date | None = Query(None, description="Lọc tới ngày (YYYY-MM-DD)"),
    svc: OrSuppliesService = Depends(get_service),
):
    """Vật tư ĐÃ DÙNG trong phòng mổ, gom theo mặt hàng — số THẬT từ silver.

    Không truyền khoảng ngày thì lấy đúng ngày báo cáo. Đây là TIÊU HAO theo ca mổ,
    không phải mức tồn kho (tồn kho thuộc M07).
    """
    return svc.supplies(
        tu_ngay.isoformat() if tu_ngay else None,
        den_ngay.isoformat() if den_ngay else None,
    )
