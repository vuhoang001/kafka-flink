"""HTTP 3 endpoint mart dược của partner — SỐ THẬT, nguồn khác phần tồn kho."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import PartnerMartsRepository
from .service import PartnerMartsService

router = APIRouter()
get_service = service_provider(PartnerMartsRepository, PartnerMartsService)


@router.get("/inventory-real", response_model=list[schemas.TonKhoPartnerRow],
            response_model_exclude_none=True)
def inventory_real(limit: int | None = Query(None),
                   svc: PartnerMartsService = Depends(get_service)):
    """Tồn kho thuốc theo mart HIS của partner (`mart_inventory_status`).

    ⚠️ KHÁC `/inventory`: nguồn khác, danh mục khác, kỳ chốt khác — hai con số
    không phải để so bằng nhau. `/inventory` mới là màn hình điều hành kho.
    """
    return svc.inventory_real(limit)


@router.get("/pharmacy-revenue", response_model=list[schemas.DoanhThuDuocRow],
            response_model_exclude_none=True)
def pharmacy_revenue(limit: int | None = Query(None),
                     svc: PartnerMartsService = Depends(get_service)):
    """Doanh thu thuốc theo ngày (`mart_pharmacy_revenue`), mới nhất trước."""
    return svc.pharmacy_revenue(limit)


@router.get("/consumption", response_model=list[schemas.TieuThuRow],
            response_model_exclude_none=True)
def consumption(limit: int | None = Query(None),
                svc: PartnerMartsService = Depends(get_service)):
    """Tiêu thụ thuốc xếp theo tiền (`mart_drug_consumption`)."""
    return svc.consumption(limit)
