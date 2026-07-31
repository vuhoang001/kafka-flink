"""HTTP /shift-gaps."""

from fastapi import APIRouter, Depends

from ...dependencies import service_provider
from . import schemas
from .repository import ShiftGapsRepository
from .service import ShiftGapsService

router = APIRouter()
get_service = service_provider(ShiftGapsRepository, ShiftGapsService)


@router.get("/shift-gaps", response_model=list[schemas.ShiftGapRow])
def shift_gaps(svc: ShiftGapsService = Depends(get_service)):
    """Ca trực còn thiếu người trong NGÀY CÓ LỊCH MỚI NHẤT — drill-down thẻ 3.

    Một dòng một (khoa × ca) chưa đủ định biên. Đọc CÙNG truy vấn với thẻ "Thiếu
    ca trực" nên số dòng ở đây luôn bằng con số trên thẻ.

    CHỈ LẤY `so_thieu > 0`. Bảng nguồn giữ cả số ÂM (phân công thừa người) vì đó
    là chuyện có thật, nhưng màn hình này hỏi "thiếu ở đâu" nên chỉ số dương mới
    thuộc về nó — xem `common/repository.py: thieu_ca_truc`.

    Neo theo `max(ngay_key)` của chính bảng lịch trực, KHÔNG theo `current_date`:
    ngày nào chưa nhập lịch thì `current_date` cho ra bảng trắng, không phân biệt
    được với "hôm nay đủ người mọi ca".
    """
    return svc.shift_gaps()
