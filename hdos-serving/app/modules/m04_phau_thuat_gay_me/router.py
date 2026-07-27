"""M04 Phẫu thuật & Gây mê — ROUTER TỔNG (aggregator).

Không còn chứa endpoint nào trực tiếp: mỗi NGHIỆP VỤ là một vertical slice trong
`features/<ten>/` gồm router/service/schemas/repository riêng. File này chỉ gom các
sub-router lại dưới cùng prefix /api/v1/m04.

Thêm nghiệp vụ mới = tạo 1 folder trong features/ rồi include router của nó ở đây.
Phần dùng chung: `common/` (schemas chia sẻ, base repository), `dependencies.py`
(wiring). Nguồn dữ liệu: app/core/sources.py (PhauThuatSources).

KHÔNG CÒN `data.py` — module này ĐÃ BỎ SẠCH MOCK, đúng như m03. Endpoint nào chưa
có nguồn thì trả RỖNG kèm nhãn nói rõ, không bao giờ trả số bịa: trên giao diện số
bịa trông y hệt số thật, và một dashboard vận hành lẫn hai thứ đó thì mọi con số
đều mất giá trị.

TÌNH TRẠNG NGUỒN — 5/5 endpoint đọc SỐ THẬT:

  Từ SILVER luồng ingest (fact_phau_thuat · fact_vat_tu_phau_thuat + dim M04):
    /kpis · /operating-rooms · /surgeries · /supplies
  Từ GOLD mart partner (mart_surgery_stats), tổng hợp theo khoa:
    /stats-by-department

NHỮNG WIDGET SPEC ĐÁNH DẤU "No" ĐÃ ĐƯỢC BỎ, không dựng bằng số bịa:
  · card "OR Utilization"          — chỉ đúng khi BV nhập liệu mổ theo giờ THỰC TẾ
  · card "SSI rate (30D)"          — nhiễm khuẩn vết mổ phần nhiều khởi phát sau
                                     khi bệnh nhân đã về nhà, HIS không có dữ liệu
  · /active-surgery (timeline ca mổ đang diễn ra) — HIS EHC không có mốc chi tiết
                                     (vào phòng / gây mê / rạch da / đóng da)
  · thanh % tồn kho của widget vật tư — tồn kho thuộc M07; ở đây chỉ có TIÊU HAO
                                     theo ca mổ (xem or_supplies/service.py)

BA DANH SÁCH CHI TIẾT (ca mổ hôm nay · tai biến · tử vong) DÙNG CHUNG một endpoint
`/surgeries?loai=…`: spec bắt ba bảng hiện cùng bộ cột, tách ba endpoint gần giống
nhau thì chúng sẽ trôi khác nhau dần.
"""

from fastapi import APIRouter

from .features.dept_stats.router import router as dept_stats
from .features.or_kpis.router import router as or_kpis
from .features.or_rooms.router import router as or_rooms
from .features.or_supplies.router import router as or_supplies
from .features.surgery_cases.router import router as surgery_cases

router = APIRouter(prefix="/api/v1/m04")

for _sub in (or_kpis, or_rooms, surgery_cases, or_supplies, dept_stats):
    router.include_router(_sub, tags=["M04 · Phẫu thuật & Gây mê"])
