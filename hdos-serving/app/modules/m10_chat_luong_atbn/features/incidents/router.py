"""HTTP /incidents."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import IncidentsRepository
from .service import IncidentsService

router = APIRouter()
get_service = service_provider(IncidentsRepository, IncidentsService)


@router.get("/incidents", response_model=schemas.IncidentPage,
            response_model_exclude_none=True)
def incidents(
    thang: str | None = Query(None, description="Tháng YYYY-MM (vd 2026-07); bỏ trống = tháng mới nhất có dữ liệu"),
    ma_loai_su_co: str | None = Query(None, description="Mức độ: NC0 / NC1 / NC2 / NC3"),
    ma_trang_thai: str | None = Query(None, description="Trạng thái RCA, vd RCA_DTRA"),
    limit: int | None = Query(None, description="Cỡ trang (mặc định 20, tối đa 100)"),
    offset: int | None = Query(None, description="Vị trí bắt đầu của trang (mặc định 0)"),
    svc: IncidentsService = Depends(get_service),
):
    """Sổ sự cố y khoa & near-miss TRONG THÁNG — phân trang, lọc mức NC / trạng thái RCA.

    Neo theo THÁNG CỦA MỐC GHI NHẬN MỚI NHẤT (không phải `current_date`, và cũng
    không theo kỳ đánh giá — sự cố cố ý không gắn `ma_ky`).

    Ô Deadline: hồ sơ ĐÃ ĐÓNG hiện `DONE`; chưa đóng thì hiện ngày hạn, kèm nhãn
    "quá hạn" nếu đã trễ. (Spec ràng thêm điều kiện "ngày hiện tại < deadline" vào
    nhánh DONE — bỏ vế đó, vì hồ sơ đóng muộn sẽ rơi khỏi cả hai nhánh; xem
    docstring của `service.py`.)

    Sắp xếp: mức NẶNG trước, rồi mới nhất trước.
    """
    return svc.incidents(thang, ma_loai_su_co, ma_trang_thai, limit, offset)
