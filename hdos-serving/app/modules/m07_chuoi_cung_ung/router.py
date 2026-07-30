"""M07 Chuỗi cung ứng — ROUTER TỔNG (aggregator).

Không còn chứa endpoint nào trực tiếp: mỗi NGHIỆP VỤ là một vertical slice trong
`features/<ten>/` gồm router/service/schemas/repository riêng. File này chỉ gom
các sub-router lại dưới cùng prefix /api/v1/m07.

Thêm nghiệp vụ mới = tạo 1 folder trong features/ rồi include router của nó ở đây.
Phần dùng chung: `common/` (schemas chia sẻ, base repository), `dependencies.py`
(wiring). Nguồn dữ liệu: app/core/sources.py (ChuoiCungUngSources).

TÌNH TRẠNG NGUỒN — 3 NHÓM, ĐỪNG LẪN:

  [1] SỐ THẬT từ SILVER luồng ingest (fact_ton_kho_snapshot + 4 dim kho):
        /kpis · /inventory · /inventory/{ma_thuoc_vtyt}
      Đây là phần dựng theo spec kho thuốc/VTYT, grain lô × kho × ngày.

  [2] SỐ THẬT từ MART DƯỢC CỦA PARTNER (polaris.hdos_dw):
        /inventory-real · /pharmacy-revenue · /consumption
      ⚠️ KHÔNG join được với [1] — khoá mặt hàng lệch hẳn (`medicineid` số vs
      `ma_thuoc_vtyt`). Số tồn ở /inventory-real KHÁC /inventory là chuyện bình
      thường: hai nguồn, hai danh mục, hai kỳ chốt.

  [3] DỮ LIỆU MẪU, mỗi dòng mang `_mock: true`:
        /purchase-orders · /vendors · /cold-chain · /tenders
      Bốn widget mua sắm & cold-chain chưa có nguồn nào trong HDOS. Giữ lại theo
      quyết định của chủ dự án (m03/m04 thì đã bỏ sạch mock) — bù lại phải gắn cờ,
      vì trên giao diện số bịa trông y hệt số thật.

ĐÃ BỎ `/kpis` BẢN CŨ. Nó đọc `dim_medicine` + `fact_inventory_snapshot` của
partner rồi đắp lên 4 card mock: card 1 và 2 là số thật, card 3 dùng NGƯỠNG BỊA
("sắp hết < 10 đơn vị" — cùng một ngưỡng cho cả nghìn viên paracetamol lẫn chục
lọ albumin), card 4 giữ nguyên số mock 5. Bốn card trông giống nhau nhưng ba mức
độ tin cậy khác nhau, không có gì trên màn hình nói ra điều đó. Bản mới đọc
`sl_ton_min` — định mức do chính bệnh viện đặt cho từng mã.

`data.py` VẪN CÒN, khác m03/m04, và chỉ còn phục vụ nhóm [3]. Hằng `KPIS` trong
đó đã thành rác — không nhóm nào được rơi về số mẫu: đọc không được thì trả rỗng
kèm nhãn "chưa đọc được kho dữ liệu".

THỨ TỰ INCLUDE CÓ Ý NGHĨA: `stock_list` (/inventory) trước `stock_detail`
(/inventory/{ma}). Hai path này không thực sự đụng nhau, nhưng thêm bất kỳ route
tĩnh nào dạng /inventory/<chữ> về sau thì nó BẮT BUỘC phải đứng trước route bắt
tham số, không thì FastAPI nuốt nó vào `{ma_thuoc_vtyt}`.
"""

from fastapi import APIRouter

from .features.kpi_detail.router import router as kpi_detail
from .features.legacy_widgets.router import router as legacy_widgets
from .features.partner_marts.router import router as partner_marts
from .features.stock_detail.router import router as stock_detail
from .features.stock_kpis.router import router as stock_kpis
from .features.stock_list.router import router as stock_list

router = APIRouter(prefix="/api/v1/m07")

for _sub in (stock_kpis, kpi_detail, stock_list, stock_detail, partner_marts, legacy_widgets):
    router.include_router(_sub, tags=["M07 · Chuỗi cung ứng"])
