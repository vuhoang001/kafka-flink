"""M02 Giường bệnh & Nội trú — ROUTER TỔNG (aggregator).

Không còn chứa endpoint nào trực tiếp: mỗi NGHIỆP VỤ là một vertical slice trong
`features/<ten>/` gồm router/service/repository/schemas riêng. File này chỉ gom
các sub-router lại dưới cùng prefix /api/v1/m02.

Thêm nghiệp vụ mới = tạo 1 folder trong features/ rồi include router của nó ở đây.
Phần dùng chung: `common/` (schemas chia sẻ, ngưỡng status, base repository, phân
trang), `dependencies.py` (wiring), `data.py` (mock). Nguồn dữ liệu:
app/core/sources.py (NoiTruSources → warehouse HIS `hdos_dw`).
"""

from fastapi import APIRouter

from .features.bed_census.router import router as bed_census
from .features.bor_by_department.router import router as bor_by_department
from .features.departments.router import router as departments
from .features.inpatients.router import router as inpatients
from .features.kpis.router import router as kpis
from .features.los_by_department.router import router as los_by_department
from .features.los_detail.router import router as los_detail
from .features.sepsis_alerts.router import router as sepsis_alerts

router = APIRouter(prefix="/api/v1/m02")

for _sub in (
    kpis, departments, inpatients, los_by_department,
    # Drill-down của 4 card KPI (mở từ mũi tên trên tile).
    bor_by_department, bed_census, sepsis_alerts, los_detail,
):
    router.include_router(_sub, tags=["M02 · Giường & Nội trú"])
