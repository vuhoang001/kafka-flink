"""M10 Chất lượng & An toàn người bệnh — ROUTER TỔNG (aggregator).

Không còn chứa endpoint nào trực tiếp: mỗi NGHIỆP VỤ là một vertical slice trong
`features/<ten>/` gồm router/service/schemas/repository riêng. File này chỉ gom các
sub-router lại dưới cùng prefix /api/v1/m10.

Thêm nghiệp vụ mới = tạo 1 folder trong features/ rồi include router của nó ở đây.
Phần dùng chung: `common/` (schemas chia sẻ, base repository), `dependencies.py`
(wiring). Nguồn dữ liệu: app/core/sources.py (ChatLuongSources).

KHÔNG CÒN `data.py` — module này ĐÃ BỎ SẠCH MOCK, đúng như m03/m04. Endpoint nào
chưa có nguồn thì trả RỖNG kèm nhãn nói rõ, không bao giờ trả số bịa: trên giao
diện số bịa trông y hệt số thật, và một dashboard vận hành lẫn hai thứ đó thì mọi
con số đều mất giá trị.

TÌNH TRẠNG NGUỒN — 7/7 endpoint đọc SỐ THẬT từ SILVER luồng ingest:

  Từ `fact_danh_gia_tieu_chi_chat_luong` + 3 dim (83 tiêu chí BYT, QĐ6858-2016):
    /kpis (card 1) · /byt-criteria · /byt-criteria/detail
  Từ `fact_giam_sat_nhiem_khuan` + `dim_chi_tieu_ksnk` (giám sát nhiễm khuẩn):
    /kpis (card 3) · /hai · /hai/detail
  Từ `fact_su_co_y_khoa` + `dim_loai_su_co` + `dim_trang_thai_rca`:
    /kpis (card 2) · /incidents
  Từ toàn bộ danh mục M10:
    /filters

BA MỐC KỲ KHÁC NHAU TRÊN CÙNG MỘT MÀN HÌNH — điều quan trọng nhất phải biết về
module này. 83 tiêu chí chấm theo QUÝ (phòng QLCL nộp), giám sát nhiễm khuẩn theo
THÁNG (phòng KSNK nộp), sự cố y khoa ghi nhận theo THỜI ĐIỂM (không gắn kỳ). Ba
phòng nộp theo ba nhịp và không có gì bảo đảm chúng cùng kỳ, nên MỖI CARD MANG
NHÃN KỲ RIÊNG thay vì một nhãn chung ở đầu trang. Gộp thành một nhãn là hứa một
điều không đúng.

NHỮNG THỨ CỦA SPEC ĐÃ ĐƯỢC BỎ hoặc SỬA — cùng lý do, đều đã đối chiếu:

  · card "Tỷ lệ tiêu chí có dữ liệu tự động (60/83)" — spec đánh dấu Display "No".
    Cột `nguon_du_lieu` vẫn nạp và vẫn trả trong drill-down nên dựng lại là một
    câu `count_if`, không phải làm lại dữ liệu.
  · endpoint `/surgery-safety` (cũ, đọc `mart_surgery_stats` của partner) — KHÔNG
    consumer nào gọi, và an toàn phẫu thuật theo khoa đã có ở
    `/api/v1/m04/stats-by-department`. Hai bản sao của cùng một con số ở hai module
    là cách chắc chắn nhất để chúng trôi khác nhau.
  · quy tắc ô Deadline — spec ràng "ngày hiện tại < deadline VÀ đã đóng → DONE";
    bỏ vế so ngày, vì hồ sơ ĐÓNG MUỘN rơi khỏi cả hai nhánh (xem
    `features/incidents/service.py`).
  · HAI Rate tổng hợp — gộp nhóm THIET_BI + PHAU_THUAT như đã chốt, NHƯNG chỉ gộp
    những chỉ tiêu cùng `he_so_quy_doi = 1000`: mẫu số của SSI là số ca phẫu thuật,
    cộng vào số ngày-thiết bị rồi nhân 1000 thì con số ra không có đơn vị nào cả
    (xem `common/repository.py`, bẫy #5).

THỨ TỰ INCLUDE CÓ Ý NGHĨA: `criteria_top` (/byt-criteria) trước `criteria_detail`
(/byt-criteria/detail), và `hai_chart` (/hai) trước `hai_detail` (/hai/detail).
Hai cặp path này không thực sự đụng nhau vì cả bốn đều tĩnh, nhưng thêm bất kỳ
route bắt tham số nào dạng /byt-criteria/{ma} về sau thì nó BẮT BUỘC phải đứng
sau route tĩnh, không thì FastAPI nuốt "detail" vào tham số.
"""

from fastapi import APIRouter

from .features.criteria_detail.router import router as criteria_detail
from .features.criteria_top.router import router as criteria_top
from .features.filters.router import router as filters
from .features.hai_chart.router import router as hai_chart
from .features.hai_detail.router import router as hai_detail
from .features.incidents.router import router as incidents
from .features.quality_kpis.router import router as quality_kpis

router = APIRouter(prefix="/api/v1/m10")

for _sub in (quality_kpis, criteria_top, criteria_detail, hai_chart, hai_detail,
             incidents, filters):
    router.include_router(_sub, tags=["M10 · Chất lượng & ATBN"])
