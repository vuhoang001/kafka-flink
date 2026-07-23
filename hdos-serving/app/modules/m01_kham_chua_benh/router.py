"""M01 Khám chữa bệnh — ROUTER TỔNG (aggregator).

Không còn chứa endpoint nào trực tiếp: mỗi NGHIỆP VỤ là một vertical slice trong
`features/<ten>/` gồm router/service/repository/schemas riêng. File này chỉ gom
các sub-router lại dưới cùng prefix /api/v1/m01.

Thêm nghiệp vụ mới = tạo 1 folder trong features/ rồi include router của nó ở đây.
Phần dùng chung: `common/` (schemas chia sẻ, status, base repository),
`dependencies.py` (wiring), `data.py` (mock). Nguồn dữ liệu: app/core/sources.py.
"""

from fastapi import APIRouter

from .features.clinic_rooms.router import router as clinic_rooms
from .features.emergency_cases.router import router as emergency_cases
from .features.emergency_unassigned.router import router as emergency_unassigned
from .features.emergency_visits.router import router as emergency_visits
from .features.flow_daily.router import router as flow_daily
from .features.forecast.router import router as forecast
from .features.kpis.router import router as kpis
from .features.max_waiting_by_day.router import router as max_waiting_by_day
from .features.patient_flow.router import router as patient_flow
from .features.patient_flow_steps.router import router as patient_flow_steps
from .features.patients_in_exam.router import router as patients_in_exam
from .features.silver_flow_daily.router import router as silver_flow_daily
from .features.silver_kpis.router import router as silver_kpis
from .features.silver_visits_by_department.router import router as silver_visits_by_department
from .features.status_breakdown.router import router as status_breakdown
from .features.visits_by_department.router import router as visits_by_department
from .features.waiting_patients.router import router as waiting_patients

router = APIRouter(prefix="/api/v1/m01")

for _sub in (
    kpis, visits_by_department, clinic_rooms, emergency_cases, patient_flow, flow_daily,
    patient_flow_steps, status_breakdown,
    silver_kpis, silver_visits_by_department, silver_flow_daily,
    patients_in_exam, emergency_visits, emergency_unassigned, waiting_patients,
    max_waiting_by_day, forecast,
):
    router.include_router(_sub, tags=["M01 · Khám chữa bệnh"])
