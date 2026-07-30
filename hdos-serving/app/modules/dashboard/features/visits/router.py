"""HTTP /visits."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import SORTS, VisitsRepository
from .service import VisitsService

router = APIRouter()
get_service = service_provider(VisitsRepository, VisitsService)


@router.get("/visits", response_model=schemas.VisitsPage)
def visits(
    page: int = Query(1, ge=1, description="Trang hiện tại (1-based)"),
    page_size: int = Query(20, ge=1, le=100, description="Số dòng mỗi trang"),
    ngay: str | None = Query(None, description="Ngày đăng ký khám (YYYY-MM-DD). Bỏ trống = hôm nay"),
    q: str | None = Query(None, description="Tìm theo tên hoặc mã bệnh nhân (khớp một phần)"),
    trang_thai_kham: int | None = Query(
        None, ge=1, le=3, description="Trạng thái khám: 1 Đang chờ · 2 Đang khám · 3 Đã khám xong"),
    trang_thai_xn: int | None = Query(
        None, ge=1, le=6,
        description="Trạng thái XN: 1 Chờ XN · 2 Đã lấy mẫu · 3 Đang XN · 4 Đã trả KQ · "
                    "5 Đã duyệt KQ · 6 Không có XN"),
    khoa: str | None = Query(None, description="Tên khoa/phòng (khớp đúng)"),
    cap_cuu: bool | None = Query(None, description="Chỉ ca cấp cứu (true) / không cấp cứu (false)"),
    thanh_toan: int | None = Query(
        None, ge=1, le=3,
        description="Thanh toán: 1 Chưa tạm ứng · 2 Đã tạm ứng · 3 Đã thanh toán"),
    sort: str = Query("moi_nhat", description=f"Sắp xếp: {' · '.join(SORTS)}"),
    svc: VisitsService = Depends(get_service),
):
    """Danh sách lượt khám trong ngày — drill-down tile "Lượt khám hôm nay".

    Dải tổng hợp (`tong_luot`, `ty_le_tang_pct`) tính trên TOÀN NGÀY, không theo
    filter, nên luôn khớp con số trên tile vừa bấm.
    """
    return svc.visits(page, page_size, sort, ngay, q, trang_thai_kham,
                      trang_thai_xn, khoa, cap_cuu, thanh_toan)
