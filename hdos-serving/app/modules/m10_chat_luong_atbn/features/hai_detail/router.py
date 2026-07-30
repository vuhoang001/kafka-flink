"""HTTP /hai/detail."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import HaiDetailRepository
from .service import HaiDetailService

router = APIRouter()
get_service = service_provider(HaiDetailRepository, HaiDetailService)


@router.get("/hai/detail", response_model=schemas.HaiDetailPage,
            response_model_exclude_none=True)
def hai_detail(
    ma_ky: str | None = Query(None, description="Mã kỳ tháng (vd 2026-M07); bỏ trống = kỳ hiện hành"),
    ma_phong_ban: str | None = Query(None, description="Mã khoa, hoặc TOAN_VIEN"),
    ma_chi_tieu: str | None = Query(None, description="Mã chỉ tiêu KSNK, vd CLABSI"),
    limit: int | None = Query(None, description="Cỡ trang (mặc định 20, tối đa 100)"),
    offset: int | None = Query(None, description="Vị trí bắt đầu của trang (mặc định 0)"),
    svc: HaiDetailService = Depends(get_service),
):
    """Drill-down card "HAI Rate" — giám sát nhiễm khuẩn theo TỪNG KHOA.

    Grain đúng bằng grain của fact (1 chỉ tiêu × 1 kỳ × 1 khoa), không gộp: mục
    đích của bảng này là chỉ ra khoa nào đang kéo tỷ lệ lên.

    Cột theo spec: mã phòng ban · mã/tên chỉ tiêu · số ca nhiễm khuẩn · số ngày
    nguy cơ cộng dồn · điểm đánh giá · điểm tối đa. Dòng VƯỢT NGƯỠNG xếp lên đầu.

    `ty_le` do ta tính lại từ tử/mẫu; `ty_le_ben_gui` là số phòng KSNK gửi kèm —
    hai số lệch nhau nghĩa là hai bên hiểu khác nhau về mẫu số.
    """
    return svc.detail(ma_ky, ma_phong_ban, ma_chi_tieu, limit, offset)
