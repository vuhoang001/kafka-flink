"""HTTP /inventory."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import StockListRepository
from .service import StockListService

router = APIRouter()
get_service = service_provider(StockListRepository, StockListService)


@router.get("/inventory", response_model=schemas.InventoryList,
            response_model_exclude_none=True)
def inventory(
    status: str | None = Query(None, description="Trạng thái tồn: OUT / LOW / OK"),
    q: str | None = Query(None, description="Tìm theo mã, tên thương mại hoặc hoạt chất"),
    abc: str | None = Query(None, description="Nhóm ABC: A / B / C / CHUA (chưa phân loại)"),
    ven: str | None = Query(None, description="Nhóm VEN: V / E / N / CHUA"),
    phan_loai: str | None = Query(None, description="Thuốc nội trú / VTYT hao phí / Hoá chất"),
    kho: str | None = Query(None, description="Mã kho, vd KHO01"),
    limit: int | None = Query(None, description="Cỡ trang (mặc định 20, tối đa 200)"),
    offset: int | None = Query(None, description="Vị trí bắt đầu của trang (mặc định 0)"),
    svc: StockListService = Depends(get_service),
):
    """Danh sách tồn kho thuốc/VTYT tại NGÀY CHỐT MỚI NHẤT — có phân trang.

    Tồn là TỔNG các lô × các kho của một mã; hạn dùng là hạn SỚM NHẤT trong các lô
    còn tồn (FEFO). Trạng thái: OUT (tồn ≤ 0) · LOW (0 < tồn < định mức) · OK.

    BA CON SỐ, ĐỪNG LẪN:
      · `total` — tổng bản ghi KHỚP BỘ LỌC (mẫu số phân trang)
      · `dem`   — số của 4 chip, đếm trên TOÀN danh mục, KHÔNG đổi theo bộ lọc
      · `len(items)` — số dòng của trang hiện tại

    Giá trị lọc lạ thì BỎ QUA bộ lọc đó, không trả 400: chip/dropdown là thứ người
    dùng bấm, một link cũ dán lại không được làm trắng trang.
    """
    return svc.inventory(status, q, abc, ven, phan_loai, kho, limit, offset)
