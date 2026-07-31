"""HTTP /kpis."""

from fastapi import APIRouter, Depends

from ...dependencies import service_provider
from . import schemas
from .repository import KpisRepository
from .service import KpisService

router = APIRouter()
get_service = service_provider(KpisRepository, KpisService)


# exclude_none: thẻ không có đơn vị thì KHÔNG gửi key `unit`. FE parse
# `unit: z.string().optional()` — nhận string/undefined, KHÔNG nhận null; gửi
# unit=null làm vỡ Zod → sập cả trang (bài học `dashboard/features/kpis`).
@router.get("/kpis", response_model=list[schemas.KpiCard],
            response_model_exclude_none=True)
def kpis(svc: KpisService = Depends(get_service)):
    """4 thẻ thống kê nhân sự — số THẬT từ silver luồng ingest.

    · Tổng nhân sự          — sĩ số `dim_nhan_vien`, phân rã BS · ĐD · KTV
    · Đang nghỉ/phép        — trạng thái vắng mặt ở tháng KPI mới nhất + % lực lượng
    · Thiếu ca trực         — số lượt ca chưa đủ người trong ngày có lịch mới nhất
    · CCHN hết hạn 90 ngày  — số NGƯỜI có chứng chỉ hành nghề sắp hết hạn

    BỐN THẺ, BA MỐC NEO KHÁC NHAU — mỗi thẻ mang nhãn mốc của nó trong `trend`
    thay vì một nhãn chung ở đầu trang: sĩ số là hiện tại, KPI theo THÁNG, lịch
    trực theo NGÀY, còn hạn chứng chỉ so với HÔM NAY. Gộp thành một nhãn là hứa
    một điều không đúng.
    """
    return svc.kpis()
