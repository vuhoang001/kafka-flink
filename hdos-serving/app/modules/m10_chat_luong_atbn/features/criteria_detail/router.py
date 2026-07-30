"""HTTP /byt-criteria/detail."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import CriteriaDetailRepository
from .service import CriteriaDetailService

router = APIRouter()
get_service = service_provider(CriteriaDetailRepository, CriteriaDetailService)


@router.get("/byt-criteria/detail", response_model=schemas.CriteriaDetailPage,
            response_model_exclude_none=True)
def byt_criteria_detail(
    ma_ky: str | None = Query(None, description="Mã kỳ (vd 2026-Q2); bỏ trống = kỳ hiện hành"),
    ma_phan: str | None = Query(None, description="Lọc theo phần: A / B / C / D / E"),
    limit: int | None = Query(None, description="Cỡ trang (mặc định 20, tối đa 100)"),
    offset: int | None = Query(None, description="Vị trí bắt đầu của trang (mặc định 0)"),
    svc: CriteriaDetailService = Depends(get_service),
):
    """Drill-down card "83 tiêu chí BYT" — bảng đầy đủ, phân trang, lọc theo kỳ.

    Cột theo spec: mã tiêu chí · tên tiêu chí · điểm đánh giá · điểm tối đa (kèm
    phần/chương, nguồn số liệu và ghi chú).

    KHÁC /byt-criteria: ở đây GIỮ cả tiêu chí chưa chấm / không áp dụng
    (`co_du_lieu = false`, `diem = null`) — đó thường là lý do người dùng mở bảng
    ra. Vì thế `total` (83) khác `so_co_diem` (mẫu số của điểm trung bình).
    """
    return svc.detail(ma_ky, ma_phan, limit, offset)
