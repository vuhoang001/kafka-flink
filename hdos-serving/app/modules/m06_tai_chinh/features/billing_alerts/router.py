"""HTTP /billing-alerts."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import BillingAlertsRepository
from .service import BillingAlertsService

router = APIRouter()
get_service = service_provider(BillingAlertsRepository, BillingAlertsService)


@router.get("/billing-alerts", response_model=schemas.BillingAlertPage,
            response_model_exclude_none=True)
def billing_alerts(
    ngay: str | None = Query(
        None, description="Ngày đối soát YYYY-MM-DD; bỏ trống = ngày mới nhất CÓ LỖI"),
    ma_phong_ban: str | None = Query(None, description="Lọc khoa, vd PB005"),
    limit: int | None = Query(None, description="Cỡ trang (mặc định 20, tối đa 100)"),
    offset: int | None = Query(None, description="Vị trí bắt đầu của trang"),
    q: str | None = Query(
        None, description="Tìm trong mã hồ sơ / tên bệnh nhân / tên khoa / lỗi RPA"),
    svc: BillingAlertsService = Depends(get_service),
):
    """Cảnh báo sai lệch chỉ định/thanh toán — hồ sơ RPA rà ra lỗi, sắp theo tiền rủi ro.

    PHÂN TRANG VÀ LỌC CHẠY DƯỚI DATABASE. `limit`/`offset` thành `OFFSET … LIMIT …`
    trong chính câu SQL, `ma_phong_ban`/`q` thành mệnh đề `WHERE`; `total` là phép
    đếm trên toàn bộ tập khớp bộ lọc. Front-end chỉ nhận đúng một trang và KHÔNG
    được cắt mảng thêm lần nữa — cắt hai lần thì trang 2 hiện lại dữ liệu trang 1.

    ĐÍCH ĐẾN CỦA CARD "Sai lệch RPA phát hiện": bấm card là mở bảng này với đúng bộ
    lọc của card (ngày đối soát mới nhất có lỗi), nên `tong_rui_ro` bằng đúng con
    số trên card — miễn là chưa bật thêm bộ lọc khoa/tìm kiếm nào.

    Neo theo NGÀY MỚI NHẤT CÓ LỖI, không phải ngày đối soát bất kỳ: RPA cũng quét
    những ngày sạch bong, neo vào một ngày như thế thì bảng rỗng trong khi vẫn còn
    hồ sơ chưa xử lý của hôm trước.

    Cột "Action" của spec không có ở đây — spec đánh Display = No (chức năng phát
    triển sau).
    """
    return svc.alerts(ngay, ma_phong_ban, limit, offset, q)
