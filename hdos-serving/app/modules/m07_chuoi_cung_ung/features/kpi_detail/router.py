"""HTTP /kpis/detail."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import KpiDetailRepository
from .service import KpiDetailService

router = APIRouter()
get_service = service_provider(KpiDetailRepository, KpiDetailService)


# ⚠️ Route TĨNH `/kpis/detail` phải include TRƯỚC `/inventory/{ma_thuoc_vtyt}`?
# Không — hai path khác nhánh nên không đụng. Nhưng `/kpis/detail` PHẢI đứng cùng
# nhánh với `/kpis`, và vì `/kpis` không bắt tham số nên thứ tự tuỳ ý.
@router.get("/kpis/detail", response_model=schemas.KpiDetail,
            response_model_exclude_none=True)
def kpi_detail(
    loai: str = Query("tong_ma",
                      description="tong_ma · het_kho_av · sap_het · can_date"),
    q: str | None = Query(None, description="Tìm theo mã, tên thương mại hoặc hoạt chất"),
    abc: str | None = Query(None, description="Nhóm ABC: A / B / C / CHUA"),
    ven: str | None = Query(None, description="Nhóm VEN: V / E / N / CHUA"),
    phan_loai: str | None = Query(None, description="Thuốc nội trú / VTYT hao phí / Hoá chất"),
    kho: str | None = Query(None, description="Mã kho, vd KHO01"),
    limit: int | None = Query(None, description="Cỡ trang (mặc định 20, tối đa 200)"),
    offset: int | None = Query(None, description="Vị trí bắt đầu của trang"),
    svc: KpiDetailService = Depends(get_service),
):
    """Drill-down của MỘT card KPI — danh sách đứng sau con số đó.

    Điều kiện lọc chép đúng từ câu đếm của card, nên `total_card` LUÔN khớp giá
    trị trên card. Các bộ lọc phụ (q/abc/ven/phan_loai/kho) THU HẸP tập đó và cho
    ra `total` — mẫu số phân trang. Luôn `total <= total_card`.

    Ba loại đầu trả `items` (hạt MÃ). `can_date` trả `lo` (hạt LÔ) — cùng một mặt
    hàng có thể có lô cận date và lô hạn còn dài. Xem `don_vi` để biết `total`
    đang đếm mã hay lô.
    """
    return svc.detail(loai, q, abc, ven, phan_loai, kho, limit, offset)
