"""HTTP /byt-criteria."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import CriteriaTopRepository
from .service import CriteriaTopService

router = APIRouter()
get_service = service_provider(CriteriaTopRepository, CriteriaTopService)


@router.get("/byt-criteria", response_model=schemas.CriteriaTop,
            response_model_exclude_none=True)
def byt_criteria(
    ma_ky: str | None = Query(None, description="Mã kỳ (vd 2026-Q2); bỏ trống = kỳ hiện hành"),
    limit: int | None = Query(None, description="Số tiêu chí (mặc định 10, tối đa 83)"),
    svc: CriteriaTopService = Depends(get_service),
):
    """83 tiêu chí BYT — Top N ĐIỂM THẤP NHẤT của một kỳ (biểu đồ "cần cải thiện").

    Chỉ tính điểm chấm ở CẤP VIỆN (`ma_phong_ban = TOAN_VIEN`), bản ghi còn hiệu
    lực và tiêu chí CÓ số liệu. `diem_toi_da` lấy từ danh mục, không hard-code 5.

    Mã kỳ không tồn tại thì LÙI VỀ kỳ hiện hành thay vì trả 400 — `ma_ky` trong
    kết quả cho biết kỳ thật sự đang xem.
    """
    return svc.top(ma_ky, limit)
