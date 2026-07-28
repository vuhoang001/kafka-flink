"""M03 Cận lâm sàng (XN + CĐHA) — ROUTER TỔNG (aggregator).

Không còn chứa endpoint nào trực tiếp: mỗi NGHIỆP VỤ là một vertical slice trong
`features/<ten>/` gồm router/service/schemas riêng (+ repository nếu có đọc dữ
liệu). File này chỉ gom các sub-router lại dưới cùng prefix /api/v1/m03.

Thêm nghiệp vụ mới = tạo 1 folder trong features/ rồi include router của nó ở đây.
Phần dùng chung: `common/` (schemas chia sẻ, base repository), `dependencies.py`
(wiring). Nguồn dữ liệu: app/core/sources.py (ClsSources).

KHÔNG CÒN `data.py` — module này ĐÃ BỎ SẠCH MOCK. Endpoint nào chưa có nguồn thì
trả RỖNG kèm nhãn nói rõ, không bao giờ trả số bịa: trên giao diện số bịa trông y
hệt số thật, và một dashboard vận hành lẫn hai thứ đó thì mọi con số đều mất giá trị.

TÌNH TRẠNG NGUỒN (cập nhật theo spec M03) — 7/9 endpoint đọc SỐ THẬT, TẤT CẢ từ
SILVER luồng ingest (fact_ket_qua_xn · fact_cdha · fact_pacs_storage + dim CLS):

    /lab/kpis · /lab/tat · /lab/critical-values · /lab/sample-pipeline
    /lab/pending-samples · /lab/tat-detail · /radiology/kpis · /radiology/orders
    /radiology/kpi-daily · /radiology/orders-detail

  Không còn endpoint nào đọc GOLD: hai `*/kpi-daily` đã chuyển sang silver ngày
  27/07/2026 vì mart partner đóng băng ở 2026-06-03 (lý do đầy đủ trong
  `radiology_kpi_daily/repository.py`).

  ĐÃ BỎ `/lab/kpi-daily` (27/07/2026): front-end bỏ biểu đồ "Xu hướng xét nghiệm
  theo ngày" nên endpoint mất consumer duy nhất. Cần dựng lại thì lấy từ git —
  câu SQL vẫn dùng được, chỉ đổi tên nhóm cần loại khỏi TAT.

  KHÔNG CÓ NGUỒN — trả RỖNG (không mock):
    /ai/kpis · /ai/flags   (chỉ số mô hình là kết quả đánh giá mô hình, không nằm
                            trong lakehouse; `fact_cdha` chưa có cột cờ AI để đếm)

NHỮNG WIDGET SPEC ĐÁNH DẤU "No" ĐÃ ĐƯỢC BỎ, không dựng bằng số bịa:
  · card "Critical Values đợi ack" + 2 cột ack/re-push  — HIS không lưu mốc xác nhận
  · 2 bậc phễu "Đang vận chuyển" / "Đã nhận mẫu"        — bệnh viện còn lấy mẫu thủ công
  · panel tỷ lệ từ chối mẫu / QC / delta check          — chưa có nguồn trên HIS EHC
  · ngưỡng chuẩn + cảnh báo màu trên 2 card TAT         — chờ chốt quy định BYT theo hạng BV
  · cột Action xem phim của bảng CĐHA                   — đọc kết quả trên HIS/PACS Viewer
"""

from fastapi import APIRouter

from .features.ai_flags.router import router as ai_flags
from .features.ai_kpis.router import router as ai_kpis
from .features.lab_critical_values.router import router as lab_critical_values
from .features.lab_kpis.router import router as lab_kpis
from .features.lab_pending_samples.router import router as lab_pending_samples
from .features.lab_sample_pipeline.router import router as lab_sample_pipeline
from .features.lab_tat_detail.router import router as lab_tat_detail
from .features.lab_tat.router import router as lab_tat
from .features.radiology_kpi_daily.router import router as radiology_kpi_daily
from .features.radiology_kpis.router import router as radiology_kpis
from .features.radiology_orders_detail.router import router as radiology_orders_detail
from .features.radiology_orders.router import router as radiology_orders

router = APIRouter(prefix="/api/v1/m03")

for _sub in (
    # Xét nghiệm
    lab_kpis, lab_critical_values, lab_tat, lab_sample_pipeline,
    # Drill-down của các card KPI xét nghiệm
    lab_pending_samples, lab_tat_detail,
    # Chẩn đoán hình ảnh
    radiology_kpis, radiology_kpi_daily, radiology_orders,
    # Drill-down của 3 card KPI chẩn đoán hình ảnh
    radiology_orders_detail,
    # AI đọc phim
    ai_kpis, ai_flags,
):
    router.include_router(_sub, tags=["M03 · Cận lâm sàng (XN + CĐHA)"])
