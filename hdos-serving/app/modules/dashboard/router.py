"""Executive Dashboard — ROUTER TỔNG (aggregator).

Không còn chứa endpoint nào trực tiếp: mỗi NGHIỆP VỤ là một vertical slice trong
`features/<ten>/` gồm router/service/repository/schemas riêng. File này chỉ gom các
sub-router lại dưới cùng prefix /api/v1/dashboard.

Thêm nghiệp vụ mới = tạo 1 folder trong features/ rồi include router của nó ở đây.
Phần dùng chung: `common/` (schemas chia sẻ, ngưỡng status, base repository, danh
mục trạng thái khám, ánh xạ nhóm khoa), `dependencies.py` (wiring), `data.py` (mock).
Nguồn dữ liệu: app/core/sources.py (ExecutiveSources → silver luồng ingest, gold mart
partner cho phần doanh thu).

BỐN WIDGET, theo đúng các dòng spec có Display = Yes:
  /kpis              — 4 card KPI chính                      (spec 1–7)
  /bed-occupancy     — Công suất giường theo khoa            (spec 10–13)
  /care-status       — Tổng hợp tình hình khám chữa bệnh      (spec 15–22)
  /revenue-breakdown — Phân loại doanh thu theo đối tượng    (spec 23–25)

BỐN DRILL-DOWN, mỗi tile KPI một cái (mở từ mũi tên trên tile):
  /visits            ← tile "Lượt khám hôm nay"
  /revenue-daily     ← tile "Doanh thu"
  /inpatients        ← tile "BN nội trú"
  /bor-by-department ← tile "BOR toàn viện"

Cả bốn đều có phân trang + bộ lọc, và phần TỔNG HỢP của chúng đọc ĐÚNG truy vấn nền
mà card KPI dùng (xem `features/kpis/repository.py`) — nên dải tổng hợp trong drawer
luôn khớp con số trên tile vừa bấm, kể cả khi người dùng đang lọc còn một dòng.

ĐIỀU KHÁC BIỆT SO VỚI M01–M04: màn này KHÔNG sở hữu dim/fact nào. Nó chỉ tổng hợp
lại bảng của các module nghiệp vụ — `fact_kham_chua_benh` (M01),
`fact_giuong_thay_doi` + `fact_dieu_tri` + `dim_phong_ban` (M02), `fact_thu_ngan`
(M06, chưa nạp). Cần số mới thì bảng phải sinh ra ở module chủ của nghiệp vụ đó rồi
dashboard đọc lại; đừng nạp bảng riêng cho dashboard, nếu không sẽ có hai nguồn cho
cùng một con số.

Vì là màn TỔNG HỢP, mỗi con số ở đây đều có một tile/bảng tương ứng ở màn chi tiết,
và HAI BÊN PHẢI KHỚP. Đã sai một lần: /kpis đếm đợt điều trị cho BOR trong khi M02
đếm giường → hai tile cùng tên "BOR toàn viện" hiện 76% và 68%. Thêm chỉ số mới thì
tìm module chủ của nó và dùng ĐÚNG công thức bên đó, đừng tự viết lại từ fact.
"""

from fastapi import APIRouter

from .features.bed_occupancy.router import router as bed_occupancy
from .features.bor_by_department.router import router as bor_by_department
from .features.care_status.router import router as care_status
from .features.inpatients.router import router as inpatients
from .features.kpis.router import router as kpis
from .features.legacy.router import router as legacy
from .features.revenue_breakdown.router import router as revenue_breakdown
from .features.revenue_daily.router import router as revenue_daily
from .features.visits.router import router as visits

router = APIRouter(prefix="/api/v1/dashboard")

for _sub in (
    kpis, bed_occupancy, care_status, revenue_breakdown,
    # Drill-down của 4 card KPI (mở từ mũi tên trên tile).
    visits, revenue_daily, inpatients, bor_by_department,
    # Endpoint ngoài spec màn mới (mock) — xem docstring của slice.
    legacy,
):
    router.include_router(_sub, tags=["Executive Dashboard"])
