"""HTTP /inpatients."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import SORTS, InpatientsRepository
from .service import InpatientsService

router = APIRouter()
get_service = service_provider(InpatientsRepository, InpatientsService)


@router.get("/inpatients", response_model=schemas.InpatientsPage)
def inpatients(
    page: int = Query(1, ge=1, description="Trang hiện tại (1-based)"),
    page_size: int = Query(20, ge=1, le=100, description="Số dòng mỗi trang"),
    q: str | None = Query(None, description="Tìm theo tên hoặc mã bệnh nhân (khớp một phần)"),
    bac_si: str | None = Query(
        None, description="Tìm theo tên hoặc mã bác sĩ điều trị (khớp một phần)"),
    khoa: str | None = Query(None, description="Tên khoa (khớp đúng)"),
    nguy_kich: bool | None = Query(None, description="Chỉ ca nguy kịch (true) / không (false)"),
    nhap_hom_nay: bool | None = Query(
        None, description="Chỉ ca nhập viện trong ngày hôm nay (sub chỉ số của tile)"),
    tu_ngay: str | None = Query(None, description="Nhập viện TỪ ngày (YYYY-MM-DD, tính cả ngày này)"),
    den_ngay: str | None = Query(None, description="Nhập viện ĐẾN ngày (YYYY-MM-DD, tính cả ngày này)"),
    co_giuong: bool | None = Query(
        None, description="true = đã được gán giường · false = CHƯA có giường "
                          "(đúng phần chênh giữa số BN nội trú và số giường đang dùng)"),
    sort: str = Query("nguy_kich", description=f"Sắp xếp: {' · '.join(SORTS)}"),
    svc: InpatientsService = Depends(get_service),
):
    """Danh sách BN ĐANG nội trú — drill-down tile "BN nội trú".

    Chỉ đợt điều trị chưa ra viện, khớp đúng con số trên tile. Lọc `co_giuong=false`
    để xem riêng những ca chưa được gán giường.
    """
    return svc.inpatients(page, page_size, sort, q, khoa, nguy_kich,
                          nhap_hom_nay, tu_ngay, den_ngay, co_giuong, bac_si)
