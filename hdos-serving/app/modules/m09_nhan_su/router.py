"""M09 Nhân sự & Credentialing. ROUTER TỔNG (aggregator).

Không còn chứa endpoint nào trực tiếp: mỗi NGHIỆP VỤ là một vertical slice trong
`features/<ten>/` gồm router/service/schemas/repository riêng. File này chỉ gom
các sub-router lại dưới cùng prefix /api/v1/m09.

Thêm nghiệp vụ mới = tạo 1 folder trong features/ rồi include router của nó ở
đây. Phần dùng chung: `common/` (schemas chia sẻ, base repository, quy tắc ngưỡng),
`dependencies.py` (wiring). Nguồn dữ liệu: app/core/sources.py (NhanSuSources).

KHÔNG CÒN `data.py` — module này ĐÃ BỎ SẠCH MOCK, đúng như m03/m04/m06/m10.
Endpoint nào chưa có nguồn thì trả RỖNG kèm nhãn nói rõ, không bao giờ trả số
bịa: trên giao diện số bịa trông y hệt số thật.

TÌNH TRẠNG NGUỒN — 5/5 endpoint đọc SỐ THẬT từ SILVER luồng ingest:

  Từ `dim_nhan_vien` + `dim_phong_ban` (dùng chung với M01–M07):
    /kpis (thẻ 1) · /staff · /cme/progress · /credentials/expiring
  Từ `fact_kpi_van_hanh` + `dim_trang_thai_lam_viec`:
    /kpis (thẻ 2) · /staff (cột KPI tháng, cột Trạng thái)
  Từ `fact_ca_truc_khoa_ngay` + `dim_ca_truc`:
    /kpis (thẻ 3) · /shift-gaps
  Từ `dim_chung_chi_hanh_nghe` + `dim_loai_chung_chi`:
    /kpis (thẻ 4) · /staff (cột CCHN) · /credentials/expiring
  Từ `fact_cme_tich_luy`:
    /staff (cột CME) · /cme/progress

BỐN MỐC NEO TRÊN CÙNG MỘT MÀN HÌNH — điều quan trọng nhất phải biết về module này.
Hồ sơ nhân sự là SĨ SỐ HIỆN TẠI, KPI và CME chốt theo THÁNG, lịch trực theo NGÀY,
còn hạn chứng chỉ so với HÔM NAY. Bốn nhịp đó không bao giờ cùng mốc, nên MỖI THẺ
MANG NHÃN MỐC RIÊNG trong `trend` thay vì một nhãn chung ở đầu trang. Chi tiết và
lý do: `common/repository.py`, bẫy #1.

BỐN ENDPOINT CŨ ĐÃ BỎ trong đợt dựng lại này:

  · `/shifts`     — lịch trực tuần "AI generated", TOÀN BỘ mock (sáng/chiều/đêm vs
    nhu cầu). Nội dung thật của nó nay là `/shift-gaps`, đọc
    `fact_ca_truc_khoa_ngay` — có định biên và số đã phân công thật.
  · `/alerts`     — 4 dòng cảnh báo mock cứng. Không có nguồn: HIS không ghi
    "BS X nghỉ đột xuất". Thẻ KPI + /shift-gaps + /credentials/expiring đã nói
    đúng những gì suy được từ dữ liệu.
  · `/payroll`    — bảng lương mô phỏng, tính bằng một công thức bịa ngay trong
    router (`_salary`: lương cơ bản suy từ chuỗi "CKII" trong chức danh). Lương
    nằm ở phần mềm nhân sự NGOÀI HIS; dựng bằng mock là dựng một bảng lương giả
    cho một bệnh viện thật.
  · `/workload`   — đọc `mart_staff_workload` của partner, khoá theo `ho_ten`
    (CHUỖI TÊN NGƯỜI). Nối sang `dim_nhan_vien` bằng tên là cách chắc chắn nhất
    để hai người trùng tên gộp làm một — xem `NhanSuSources`.

⚠️ FRONT-END `hdos-v3` CHỈ GỌI 3 ENDPOINT (`/kpis`, `/staff`,
`/credentials/expiring`) và cả ba đều GIỮ NGUYÊN HỢP ĐỒNG WIRE, nên màn M09 không
vỡ. Hai endpoint mới (`/shift-gaps`, `/cme/progress`) là phần spec yêu cầu mà FE
chưa dựng: tab "Credentialing & CME" hiện mới có bảng chứng chỉ, chưa có bảng CME
progress.

THỨ TỰ INCLUDE CÓ Ý NGHĨA: `/credentials/expiring` và `/cme/progress` đều là route
TĨNH nên hôm nay không đụng nhau, nhưng thêm bất kỳ route bắt tham số nào dạng
`/credentials/{id}` về sau thì nó BẮT BUỘC phải đứng sau, không thì FastAPI nuốt
"expiring" vào tham số.
"""

from fastapi import APIRouter

from .features.cme_progress.router import router as cme_progress
from .features.credentials_expiring.router import router as credentials_expiring
from .features.kpis.router import router as kpis
from .features.shift_gaps.router import router as shift_gaps
from .features.staff.router import router as staff

router = APIRouter(prefix="/api/v1/m09")

for _sub in (kpis, staff, shift_gaps, credentials_expiring, cme_progress):
    router.include_router(_sub, tags=["M09 · Nhân sự & Credentialing"])
