"""HTTP /forecast — thuần mock nên không qua repository/nguồn dữ liệu."""

from fastapi import APIRouter, Depends

from . import schemas
from .service import ForecastService

router = APIRouter()


def get_service() -> ForecastService:
    return ForecastService()


@router.get("/forecast", response_model=schemas.Forecast)
def forecast(svc: ForecastService = Depends(get_service)):
    """Dự báo lượt khám 4 giờ tới — CÒN LÀ MOCK (mart chốt theo ngày, không có phân bố giờ)."""
    return svc.forecast()
