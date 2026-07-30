"""HTTP /revenue/hourly."""

from fastapi import APIRouter, Depends

from ...dependencies import service_provider
from . import schemas
from .repository import RevenueHourlyRepository
from .service import RevenueHourlyService

router = APIRouter()
get_service = service_provider(RevenueHourlyRepository, RevenueHourlyService)


@router.get("/revenue/hourly", response_model=schemas.HourlyResponse,
            response_model_exclude_none=True)
def revenue_hourly(svc: RevenueHourlyService = Depends(get_service)):
    """Doanh thu theo GIỜ của ngày báo cáo — cột giờ cao điểm + đường luỹ kế.

    Giờ không phát sinh đồng nào NẰM GIỮA hai giờ có thu vẫn được trả (giá trị 0)
    — đó là thông tin thật (nghỉ trưa), bỏ đi là làm phẳng một cái hố có ý nghĩa.
    Phần đuôi rỗng hai đầu ngày thì cắt.

    Chỉ số "AI Forecast EOD" của spec KHÔNG có ở đây: spec xếp nó là hạng mục dự
    báo riêng, ngoài phạm vi nghiệp vụ đã chốt.
    """
    return svc.hourly()
