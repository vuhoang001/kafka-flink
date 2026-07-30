"""HTTP /kpis."""

from fastapi import APIRouter, Depends

from ...dependencies import service_provider
from . import schemas
from .repository import RevenueKpisRepository
from .service import RevenueKpisService

router = APIRouter()
get_service = service_provider(RevenueKpisRepository, RevenueKpisService)


# exclude_none: card không có đơn vị thì KHÔNG gửi key `unit`. FE khai
# `unit: z.string().optional()` — nhận string/undefined, KHÔNG nhận null; gửi
# `unit: null` làm vỡ Zod và sập cả trang. (Đã vấp đúng lỗi này ở m03.)
@router.get("/kpis", response_model=list[schemas.KpiCard],
            response_model_exclude_none=True)
def kpis(svc: RevenueKpisService = Depends(get_service)):
    """4 KPI tab Doanh thu realtime — số THẬT từ silver.

    · Doanh thu hôm nay — kèm % kế hoạch NGÀY (suy từ kế hoạch tháng chia đều)
    · Doanh thu tháng hiện tại — lũy kế tới ngày báo cáo, kèm % kế hoạch tháng
    · Sai lệch RPA phát hiện — tiền rủi ro xuất toán của ngày đối soát mới nhất,
      kèm `theo_khoa` để bấm vào là lọc được danh sách cảnh báo
    · Đối soát BHYT — tỷ lệ hồ sơ được BHXH chấp nhận trong tháng có kết quả mới nhất

    BỐN CARD, BA MỐC NEO KHÁC NHAU (thu ngân realtime · RPA quét theo mẻ · BHXH
    trả lời theo tuần) — mỗi card mang nhãn mốc của riêng nó trong `trend`.
    """
    return svc.kpis()
