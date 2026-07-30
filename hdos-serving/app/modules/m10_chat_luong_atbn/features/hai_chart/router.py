"""HTTP /hai."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import HaiChartRepository
from .service import HaiChartService

router = APIRouter()
get_service = service_provider(HaiChartRepository, HaiChartService)


@router.get("/hai", response_model=schemas.HaiChart, response_model_exclude_none=True)
def hai(
    ma_ky: str | None = Query(None, description="Mã kỳ tháng (vd 2026-M07); bỏ trống = kỳ hiện hành"),
    svc: HaiChartService = Depends(get_service),
):
    """Biểu đồ Kiểm soát nhiễm khuẩn — mỗi chỉ tiêu một cột, kèm ngưỡng khuyến cáo.

    `ty_le` được TÍNH LẠI từ tổng tử số / tổng mẫu số × hệ số quy đổi (gộp mọi
    khoa), không lấy cột `ty_le` bên gửi — tỷ lệ là số phi cộng.

    `nguong` = ngưỡng bên gửi ghi trong kỳ, thiếu thì lùi về ngưỡng nội bộ của
    bệnh viện, cuối cùng mới tới khuyến cáo WHO. `dat_nguong` so theo `chieu_tot`
    (vệ sinh tay là CAO_TOT — càng cao càng đạt).

    Chỉ tiêu chưa nộp số trong kỳ vẫn hiện, với `ty_le = null` (KHÔNG phải 0).
    """
    return svc.hai(ma_ky)
