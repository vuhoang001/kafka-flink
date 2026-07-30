"""HTTP /filters."""

from fastapi import APIRouter, Depends

from ...dependencies import service_provider
from . import schemas
from .repository import FiltersRepository
from .service import FiltersService

router = APIRouter()
get_service = service_provider(FiltersRepository, FiltersService)


@router.get("/filters", response_model=schemas.QualityFilters)
def filters(svc: FiltersService = Depends(get_service)):
    """Giá trị CÓ THẬT trong dữ liệu để dựng mọi dropdown của màn Chất lượng.

    Front-end KHÔNG hard-code các danh mục này: thêm chỉ tiêu KSNK, thêm trạng
    thái RCA hay sang kỳ mới thì dropdown đi theo, không phải deploy lại FE.

    `ky_quy` (83 tiêu chí) và `ky_thang` (KSNK) TÁCH RIÊNG — hai nghiệp vụ, hai
    nhịp kỳ. Kỳ nào chưa ai nộp số thì không xuất hiện, để người dùng không chọn
    phải một kỳ luôn cho ra bảng rỗng.
    """
    return svc.filters()
