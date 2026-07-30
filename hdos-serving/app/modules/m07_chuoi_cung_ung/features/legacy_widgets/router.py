"""HTTP 4 widget dữ liệu mẫu.

KHÔNG khai `response_model`: shape của chúng là mock cố định, ràng thêm một model
Pydantic ở đây chỉ tạo ra thứ phải sửa hai lần khi bốn widget này được thay bằng
nguồn thật — mà lúc đó chúng sẽ thành vertical slice riêng có schema riêng.
`_mock: true` phải đi được ra ngoài, nên cũng không lọc bớt trường.
"""

from fastapi import APIRouter, Depends

from .service import LegacyWidgetsService

router = APIRouter()


def get_service() -> LegacyWidgetsService:
    """Không qua `service_provider`: service này không cần db lẫn sources."""
    return LegacyWidgetsService()


@router.get("/purchase-orders")
def purchase_orders(svc: LegacyWidgetsService = Depends(get_service)):
    """⚠️ DỮ LIỆU MẪU (`_mock: true`) — đơn hàng PO chưa nối vào HDOS."""
    return svc.purchase_orders()


@router.get("/vendors")
def vendors(svc: LegacyWidgetsService = Depends(get_service)):
    """⚠️ DỮ LIỆU MẪU (`_mock: true`) — chấm điểm nhà cung cấp chưa có nguồn."""
    return svc.vendors()


@router.get("/cold-chain")
def cold_chain(svc: LegacyWidgetsService = Depends(get_service)):
    """⚠️ DỮ LIỆU MẪU (`_mock: true`) — cần IoT/sensor nhiệt độ."""
    return svc.cold_chain()


@router.get("/tenders")
def tenders(svc: LegacyWidgetsService = Depends(get_service)):
    """⚠️ DỮ LIỆU MẪU (`_mock: true`) — tiến trình gói thầu chưa nối vào HDOS."""
    return svc.tenders()
