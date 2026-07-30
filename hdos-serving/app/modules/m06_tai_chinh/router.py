"""M06 Tài chính — doanh thu · viện phí · hồ sơ BHYT. ROUTER TỔNG (aggregator).

Không còn chứa endpoint nào trực tiếp: mỗi NGHIỆP VỤ là một vertical slice trong
`features/<ten>/` gồm router/service/schemas/repository riêng. File này chỉ gom các
sub-router lại dưới cùng prefix /api/v1/m06.

Thêm nghiệp vụ mới = tạo 1 folder trong features/ rồi include router của nó ở đây.
Phần dùng chung: `common/` (schemas chia sẻ, base repository, quy đổi tiền),
`dependencies.py` (wiring). Nguồn dữ liệu: app/core/sources.py (TaiChinhSources).

KHÔNG CÒN `data.py` — module này ĐÃ BỎ SẠCH MOCK, đúng như m03/m04/m10. Endpoint
nào chưa có nguồn thì trả RỖNG kèm nhãn nói rõ, không bao giờ trả số bịa: trên
giao diện số bịa trông y hệt số thật.

TÌNH TRẠNG NGUỒN — 8/8 endpoint đọc SỐ THẬT từ SILVER luồng ingest:

  Từ `fact_thu_ngan` + `fact_ke_hoach_doanh_thu` + `dim_doi_tuong_thanh_toan`:
    /kpis (card 1–2) · /revenue/hourly · /revenue/breakdown · /revenue/detail
  Từ `fact_ra_soat_ho_so_bhyt` + `dim_trang_thai_hs_bhyt` + `dim_ma_benh_icd10`:
    /kpis (card 3–4) · /billing-alerts · /rcm/kpis · /insurance-claims
  Gom cả bốn card vào một lối vào drill-down:
    /kpis/detail?card=…

`/kpis/detail` UỶ QUYỀN cho ba nghiệp vụ đã có (doanh thu · RPA) và chỉ tự viết
truy vấn cho card "Đối soát BHYT" — card DUY NHẤT trước đây không mở ra được gì.
Uỷ quyền thay vì chép điều kiện lọc: bản sao thứ hai của một phép đếm thì sớm
muộn trôi, và lúc đó card báo một số còn bảng bên dưới báo số khác. Bốn endpoint
gốc vẫn sống và vẫn gọi trực tiếp được; `/kpis/detail` chỉ thêm một hợp đồng
thống nhất để front-end không phải nhớ card nào ứng với endpoint nào.

`fact_chi_dinh_dich_vu` ĐƯỢC NẠP NHƯNG CHƯA ENDPOINT NÀO ĐỌC — spec ghi rõ "để lại
để phân tích Giá thành". Nó là vế "chỉ định" của cặp "chỉ định vs thanh toán" mà
card RPA nói tới, và là đầu vào của DRG/Profitability khi hai mục đó được mở.

BA NHỊP DỮ LIỆU TRÊN CÙNG MỘT MÀN HÌNH — điều quan trọng nhất phải biết về module
này. Thu ngân chạy REALTIME, RPA quét hồ sơ THEO MẺ, cơ quan BHXH trả lời theo
TUẦN. Ba nhịp đó không bao giờ cùng mốc, nên MỖI CARD MANG NHÃN MỐC RIÊNG trong
`trend` thay vì một nhãn chung ở đầu trang. Gộp thành một nhãn "hôm nay" là hứa
một điều không đúng.

NĂM ENDPOINT CŨ ĐÃ BỎ trong cùng đợt này — tất cả đều đọc mart doanh thu của
partner, và giữ lại là để HAI nguồn doanh thu song song cho cùng một màn hình:

  · `/revenue/daily`      — mart `mart_revenue_daily`. Không có trong spec màn M06;
    biểu đồ theo NGÀY của tab doanh thu là theo GIỜ, không phải theo ngày.
  · `/insurance-summary`  — mart `mart_insurance_summary`. Nội dung của nó (tổng
    hợp BHYT theo đối tượng) nay là `/revenue/breakdown` trên dữ liệu của ta.
  · `/rcm`                — pipeline 10 bước Registration→A/R, TOÀN BỘ là mock:
    HIS không ghi mốc eligibility / pre-auth / coding. Spec chốt tab này còn 3
    card + 1 bảng, cả hai đều đã có.
  · `/drg`                — DRG Costing. Spec đánh Display = No cho cả 4 widget và
    ghi "Đề xuất để lại": chưa có màn DRG nào trong HIS đã khảo sát, và chưa chốt
    được DRG grouper. Dựng bằng mock là dựng một hệ thống phân nhóm bệnh giả.
  · `/profitability`      — Lợi nhuận theo khoa. Spec cũng đánh Display = No: cần
    chi phí trực tiếp/gián tiếp theo khoa (nằm ở phần mềm kế toán NGOÀI HIS) và
    kết quả DRG Costing ở trên. Doanh thu theo khoa thì `/revenue/detail` lọc
    `ma_phong_ban` đã trả được.

⚠️ FRONT-END `hdos-v3` ĐANG GỌI `/drg` VÀ `/profitability` (xem
`src/features/finance/api/finance.api.ts`). Hai endpoint đó nay 404 — màn Tài
chính của FE phải sửa theo hợp đồng mới trong cùng đợt, y như đã làm với M04.

THỨ TỰ INCLUDE CÓ Ý NGHĨA: `/revenue/hourly`, `/revenue/breakdown`,
`/revenue/detail` đều là route TĨNH nên hôm nay không đụng nhau, nhưng thêm bất kỳ
route bắt tham số nào dạng `/revenue/{ky}` về sau thì nó BẮT BUỘC phải đứng sau ba
route này, không thì FastAPI nuốt "hourly" vào tham số.
"""

from fastapi import APIRouter

from .features.billing_alerts.router import router as billing_alerts
from .features.insurance_claims.router import router as insurance_claims
from .features.kpi_detail.router import router as kpi_detail
from .features.rcm_kpis.router import router as rcm_kpis
from .features.revenue_breakdown.router import router as revenue_breakdown
from .features.revenue_detail.router import router as revenue_detail
from .features.revenue_hourly.router import router as revenue_hourly
from .features.revenue_kpis.router import router as revenue_kpis

router = APIRouter(prefix="/api/v1/m06")

for _sub in (revenue_kpis, kpi_detail, revenue_hourly, revenue_breakdown,
             revenue_detail, billing_alerts, rcm_kpis, insurance_claims):
    router.include_router(_sub, tags=["M06 · Tài chính (doanh thu & BHYT)"])
