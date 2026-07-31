"""HTTP /cme/progress."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import CmeProgressRepository
from .service import CmeProgressService

router = APIRouter()
get_service = service_provider(CmeProgressRepository, CmeProgressService)


@router.get("/cme/progress", response_model=list[schemas.CmeProgressRow])
def cme_progress(
    nhan_vien: str | None = Query(
        None, description="Lọc theo mã nhân viên (chính xác) hoặc tên (một phần)"),
    svc: CmeProgressService = Depends(get_service),
):
    """Tiến độ đào tạo liên tục (CME) — số THẬT từ `fact_cme_tich_luy`.

    Bốn cột theo spec: Nhân viên · CME Hiện tại (giờ/định mức) · Trạng thái ·
    GAP Analysis. Ngưỡng màu: đỏ < 50% · vàng 50–99% · xanh >= 100%.

    ĐỊNH MỨC ĐỌC TỪ DỮ LIỆU (`dinh_muc_gio`), không hardcode — spec ghi ba con số
    khác nhau cho cùng chỉ số này (60 giờ · 48 giờ/2 năm theo TT 22/2013/TT-BYT ·
    "5 năm"), nên nhốt một con số vào code là chọn hộ giữa ba thứ đang mâu thuẫn.
    Bộ seed khai 48 — cái duy nhất có căn cứ pháp lý.

    LIỆT KÊ MỌI NHÂN VIÊN, kể cả người kỳ này chưa nộp giờ nào (các cột về null,
    `gap_analysis` ghi "Chưa có dữ liệu CME"). Họ chính là nhóm cần nhìn trước
    trong một bảng theo dõi tuân thủ đào tạo.

    ⚠️ Cột "Trạng thái" của spec trỏ sang sheet "Rules Cảnh báo CME" chưa được
    cung cấp; ở đây dùng đúng ba ngưỡng màu mà spec có ghi. Có sheet thật thì sửa
    `common/status.py`.
    """
    return svc.progress(nhan_vien)
