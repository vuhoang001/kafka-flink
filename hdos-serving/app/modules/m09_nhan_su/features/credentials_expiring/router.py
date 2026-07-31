"""HTTP /credentials/expiring."""

from fastapi import APIRouter, Depends, Query

from ...common.repository import NGUONG_CANH_BAO_NGAY
from ...dependencies import service_provider
from . import schemas
from .repository import CredentialsExpiringRepository
from .service import CredentialsExpiringService

router = APIRouter()
get_service = service_provider(CredentialsExpiringRepository, CredentialsExpiringService)


@router.get("/credentials/expiring",
            response_model=list[schemas.ExpiringCredentialRow])
def expiring_credentials(
    nhan_vien: str | None = Query(
        None, description="Lọc theo mã nhân viên (chính xác) hoặc tên (một phần)"),
    trong_ngay: int = Query(
        NGUONG_CANH_BAO_NGAY, ge=1, le=3650,
        description="Cửa sổ cảnh báo, tính bằng ngày (mặc định 90)"),
    tat_ca: bool = Query(
        False, description="True = liệt kê MỌI chứng chỉ, bỏ qua cửa sổ cảnh báo"),
    svc: CredentialsExpiringService = Depends(get_service),
):
    """Chứng chỉ sắp hết hạn — số THẬT từ `dim_chung_chi_hanh_nghe`.

    Trạng thái theo đúng ba ngưỡng spec, tính so với HÔM NAY:

        >= 90 ngày   → Còn hạn      (success)
        0 .. 89      → Sắp hết hạn  (warning)
        < 0          → Quá hạn      (critical)

    DANH SÁCH MẶC ĐỊNH GỒM CẢ CHỨNG CHỈ ĐÃ QUÁ HẠN, không chỉ nhóm "còn dưới 90
    ngày": đã hết hạn thì khẩn cấp hơn sắp hết hạn, mà lọc `>= 0` là đúng nhóm đó
    biến mất khỏi màn hình quản lý chứng chỉ. Muốn xem toàn bộ hồ sơ thì
    `tat_ca=true`; khi đó trạng thái "Còn hạn" mới xuất hiện.

    MỌI LOẠI CHỨNG CHỈ, MỖI TỜ MỘT DÒNG — nên số dòng ở đây LỚN HƠN thẻ "CCHN hết
    hạn 90 ngày" trên tab Tổng quan (thẻ đó chỉ đếm loại CCHN và đếm NGƯỜI). Hai
    con số khác nhau một cách có chủ ý, xem `common/repository.py` bẫy #6.

    Chứng chỉ VÔ THỜI HẠN (`ngay_het_han` NULL) không bao giờ xuất hiện: không có
    hạn thì không có gì để cảnh báo.
    """
    return svc.expiring(nhan_vien, trong_ngay, tat_ca)
