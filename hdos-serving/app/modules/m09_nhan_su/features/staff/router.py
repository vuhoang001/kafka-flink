"""HTTP /staff."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import StaffRepository
from .service import StaffService

router = APIRouter()
get_service = service_provider(StaffRepository, StaffService)


@router.get("/staff", response_model=list[schemas.StaffRow])
def staff(
    dept: str | None = Query(None, description="Lọc theo MÃ khoa (vd PB001)"),
    status: str | None = Query(
        None, description="Lọc theo MÃ trạng thái làm việc (TT01..TT10), "
                          "không phải ON/OFF/LEAVE"),
    svc: StaffService = Depends(get_service),
):
    """Bảng "Giám sát Tuân thủ & Hoạt động Nhân sự Lâm sàng" — số THẬT từ silver.

    Mỗi dòng một nhân viên: chức danh · khoa · KPI tháng · giờ CME trên định mức ·
    hạn CCHN · trạng thái làm việc.

    LIỆT KÊ MỌI NHÂN VIÊN, kể cả người chưa được chấm KPI / chưa nộp CME / chưa
    khai chứng chỉ (các ô đó về "—" hoặc 0 kèm cờ `co_kpi` / `co_cme` = false).
    Lọc họ ra thì đúng những người cần giám sát nhất lại vắng mặt khỏi bảng giám
    sát.

    ⚠️ `dept` nhận MÃ khoa (PB001), `status` nhận MÃ trạng thái của dim
    (TT01..TT10) — KHÔNG phải ba mã ON/OFF/LEAVE mà cột `status` trả về. Ba mã đó
    là kết quả GỘP 10 trạng thái cho front-end (xem `common/status.py`); lọc theo
    chúng sẽ mất khả năng tách "Nghỉ phép" khỏi "Thai sản".

    Sắp xếp mặc định: KPI thấp nhất lên đầu, người chưa chấm lên trước nữa.
    """
    return svc.staff(dept, status)
