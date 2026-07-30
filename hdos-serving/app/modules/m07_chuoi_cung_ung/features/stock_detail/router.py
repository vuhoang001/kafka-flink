"""HTTP /inventory/{ma_thuoc_vtyt}."""

from fastapi import APIRouter, Depends, Path

from ...dependencies import service_provider
from . import schemas
from .repository import StockDetailRepository
from .service import StockDetailService

router = APIRouter()
get_service = service_provider(StockDetailRepository, StockDetailService)


# ⚠️ Route này phải được include SAU `/inventory` ở aggregator — FastAPI khớp
# theo thứ tự khai, và `/inventory/{ma}` không đụng `/inventory` nên thứ tự chỉ
# là quy ước ở đây; nhưng thêm bất kỳ route tĩnh nào dạng `/inventory/xxx` về sau
# thì nó BẮT BUỘC phải đứng trước route bắt tham số này.
@router.get("/inventory/{ma_thuoc_vtyt}", response_model=schemas.StockDetail,
            response_model_exclude_none=True)
def inventory_detail(
    ma_thuoc_vtyt: str = Path(..., description="Mã thuốc/VTYT, vd T0001 hoặc VT0402"),
    svc: StockDetailService = Depends(get_service),
):
    """Chi tiết một mặt hàng: thuộc tính danh mục + phân rã TỪNG LÔ ở TỪNG KHO,
    sắp theo hạn dùng tăng dần (thứ tự FEFO)."""
    return svc.detail(ma_thuoc_vtyt)
