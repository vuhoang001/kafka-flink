"""HTTP /rcm/kpis."""

from fastapi import APIRouter, Depends

from ...dependencies import service_provider
from . import schemas
from .repository import RcmKpisRepository
from .service import RcmKpisService

router = APIRouter()
get_service = service_provider(RcmKpisRepository, RcmKpisService)


@router.get("/rcm/kpis", response_model=list[schemas.KpiCard],
            response_model_exclude_none=True)
def rcm_kpis(svc: RcmKpisService = Depends(get_service)):
    """3 KPI chu kỳ doanh thu — số THẬT từ `fact_ra_soat_ho_so_bhyt`.

    · Clean Claim Rate — % hồ sơ sạch NGAY LẦN GỬI ĐẦU (mục tiêu ≥ 95%)
    · Denial Rate — % hồ sơ bị BHXH từ chối (mục tiêu < 5%)
    · Days in A/R — số ngày TB từ lúc gửi tới lúc BHXH trả kết quả (mục tiêu ≤ 45)

    BA CHỈ SỐ, HAI MẪU SỐ: clean claim tính trên hồ sơ ĐÃ GỬI (đo chất lượng nhập
    liệu nội bộ, biết ngay khi gửi), hai chỉ số sau tính trên hồ sơ ĐÃ CÓ KẾT QUẢ
    (chỉ BHXH mới từ chối được). Dùng chung một mẫu số là chỗ làm denial rate "cải
    thiện" mỗi khi nộp thêm hồ sơ mới.

    Chiều tốt KHÁC NHAU giữa các card nên phần so sánh tháng trước nói bằng chữ
    "tốt hơn / xấu đi", không dùng mũi tên.

    Pipeline 10 bước RCM của màn cũ đã bỏ: HIS không ghi mốc eligibility /
    pre-auth / coding nên mọi con số của chúng đều phải bịa.
    """
    return svc.kpis()
