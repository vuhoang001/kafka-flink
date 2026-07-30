"""HTTP /insurance-claims."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import InsuranceClaimsRepository
from .service import InsuranceClaimsService

router = APIRouter()
get_service = service_provider(InsuranceClaimsRepository, InsuranceClaimsService)


@router.get("/insurance-claims", response_model=schemas.ClaimPage,
            response_model_exclude_none=True)
def insurance_claims(
    thang: str | None = Query(
        None, description="Tháng YYYY-MM; bỏ trống = tháng đối soát mới nhất"),
    trang_thai: str | None = Query(
        None, description="CHUA_GUI | DANG_XU_LY | TU_CHOI"),
    ma_phong_ban: str | None = Query(None, description="Lọc khoa, vd PB005"),
    limit: int | None = Query(None, description="Cỡ trang (mặc định 20, tối đa 100)"),
    offset: int | None = Query(None, description="Vị trí bắt đầu của trang"),
    svc: InsuranceClaimsService = Depends(get_service),
):
    """Hồ sơ BHYT ĐANG XỬ LÝ trong tháng — phân trang, lọc trạng thái / khoa.

    Chỉ hồ sơ CHƯA HOÀN TẤT (`trang_thai_hien_tai <> 'CHAP_NHAN'`). Sắp CHỜ LÂU
    NHẤT LÊN ĐẦU; hồ sơ chưa gửi xuống cuối vì chúng chưa nằm ở phía cơ quan bảo
    hiểm nên không tính là tồn đọng.

    Neo theo THÁNG CỦA MỐC ĐỐI SOÁT, không theo mốc nhận kết quả: hồ sơ chưa hoàn
    tất thì phần lớn chưa có mốc nhận kết quả, neo vào cột đó là loại sạch đúng
    những dòng bảng này sinh ra để hiện.

    `hanh_dong` áp sẵn quy tắc ba nhánh của spec (Nộp · Sửa · Re-submit) từ TỔ HỢP
    `trang_thai_hien_tai` + `kq_ra_soat` — xem docstring `service.py`.
    """
    return svc.claims(thang, trang_thai, ma_phong_ban, limit, offset)
