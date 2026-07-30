"""HTTP /kpis."""

from fastapi import APIRouter, Depends

from ...dependencies import service_provider
from . import schemas
from .repository import QualityKpisRepository
from .service import QualityKpisService

router = APIRouter()
get_service = service_provider(QualityKpisRepository, QualityKpisService)


# exclude_none: card không có đơn vị thì KHÔNG gửi key `unit`. FE khai
# `unit: z.string().optional()` — nhận string/undefined, KHÔNG nhận null; gửi
# `unit: null` làm vỡ Zod và sập cả trang. (Đã vấp đúng lỗi này ở m03.)
@router.get("/kpis", response_model=list[schemas.KpiCard],
            response_model_exclude_none=True)
def kpis(svc: QualityKpisService = Depends(get_service)):
    """3 KPI chất lượng & ATNB — số THẬT từ silver.

    · 83 tiêu chí BYT — điểm TB toàn viện của QUÝ hiện hành, kèm chênh lệch quý trước
    · Sự cố y khoa trong THÁNG — tổng, kèm `breakdown` tách 4 mức NC0–NC3
    · HAI Rate — ca nhiễm khuẩn / 1000 ngày-nguy cơ của THÁNG hiện hành

    BA CARD, BA MỐC KỲ KHÁC NHAU (ba phòng nộp theo ba nhịp) — mỗi card mang nhãn
    kỳ của riêng nó trong `trend`, cố ý không gộp thành một nhãn chung.

    Card "Tỷ lệ tiêu chí có dữ liệu tự động" của spec KHÔNG có ở đây: spec đánh
    dấu Display = "No".
    """
    return svc.kpis()
