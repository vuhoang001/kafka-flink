# HDOS Serving — Trạng thái dữ liệu THẬT vs MOCK theo module

> Cập nhật 2026-07-06. "Thật" = đọc từ gold marts (Iceberg/MinIO qua Trino, schema
> `hdos_gold`), map về đúng shape JSON của frontend, mock làm fallback khi Trino chưa
> sẵn (`query_or`). Dữ liệu HIS test kết thúc ~26/06/2026 → card "hôm nay" lấy **ngày
> mới nhất có dữ liệu** và ghi rõ ngày trong `trend`.

## 1. Module có dữ liệu THẬT

| Module | Endpoint thật | Nguồn gold | Ghi chú |
|---|---|---|---|
| Dashboard | `/kpis` (2/6 card), `/revenue` | mart_patient_flow_daily, mart_revenue_daily, mart_revenue_by_service_object | breakdown map về `source/actual_pct/plan_pct` |
| M01 Khám chữa bệnh | `/kpis` (1/4 card), `/flow-daily` | mart_patient_flow_daily | |
| M02 Nội trú | `/los-by-department` | mart_inpatient_los | `/kpis` (BOR/sepsis) cần trạng thái realtime — HIS batch không có; bệnh án test đều đã xuất viện |
| M03 Cận lâm sàng | `/lab/kpis`, `/radiology/kpis`, `/lab/kpi-daily`, `/radiology/kpi-daily` | mart_lab_kpi, mart_radiology_kpi | TAT lab đa phần NULL (testdate rác trong HIS) → card TAT tự giữ mock khi không có số |
| M04 Phẫu thuật | `/kpis` (2/4 card), `/stats-by-department` | mart_surgery_stats | có so_tai_bien + so_tu_vong |
| M06 Tài chính | **8/8 endpoint**: `/kpis` (4/4 card), `/kpis/detail`, `/revenue/hourly`, `/revenue/breakdown`, `/revenue/detail`, `/billing-alerts`, `/rcm/kpis`, `/insurance-claims` | **SILVER luồng ingest**: `fact_thu_ngan` · `fact_ke_hoach_doanh_thu` · `fact_ra_soat_ho_so_bhyt` (+ `fact_chi_dinh_dich_vu` đã nạp, chưa endpoint nào đọc) + 5 dim | Dựng lại 30/07/2026 theo spec Doanh thu & Chu kỳ doanh thu. **BỎ SẠCH MOCK và bỏ hẳn mart doanh thu partner** — hai nguồn song song cho một màn hình là cách chắc chắn nhất để chúng trôi khác nhau. Ba nhịp dữ liệu (thu ngân realtime · RPA theo mẻ · BHXH theo tuần) nên mỗi card mang nhãn mốc riêng. Đã gỡ `/revenue/daily`, `/insurance-summary`, `/rcm`, `/drg`, `/profitability` — 2 cái cuối spec đánh Display = No. `/kpis/detail?card=` là lối vào drill-down thống nhất cho cả 4 card: uỷ quyền cho 3 nghiệp vụ đã có, tự viết truy vấn cho card "Đối soát BHYT" (card duy nhất trước đây không mở ra được gì) |
| M07 Chuỗi cung ứng | `/kpis` (**4/4 card**), `/inventory`, `/inventory/{ma}` | **SILVER luồng ingest**: `fact_ton_kho_snapshot` + `dim_thuoc_vtyt`/`dim_kho`/`dim_phan_nhom_abc`/`dim_phan_nhom_ven` | Dựng lại 28/07/2026 theo spec kho thuốc/VTYT. Grain lô × kho × ngày; "sắp hết" so với `sl_ton_min` của TỪNG mã, không còn ngưỡng chung 10 đơn vị |
| M07 (mart partner) | `/pharmacy-revenue` | mart_pharmacy_revenue (112 dòng) | ⚠️ `/inventory-real` và `/consumption` vẫn đúng code nhưng **bảng nguồn RỖNG** — xem §3b |
| M08 Thiết bị | `/kpis` (1/5 card), `/equipment` | dim_equipment (1.028 máy) | MTBF/MTTR/PM cần log bảo trì — HIS không có |
| M09 Nhân sự | `/kpis` (1/4 card), `/workload` | dim_staff (731), mart_staff_workload | `isdanglamviec` = 0 toàn bộ trong HIS test → không đếm "đang làm việc" |
| M10 Chất lượng & ATNB | **7/7 endpoint**: `/kpis` (3/3 card), `/byt-criteria`, `/byt-criteria/detail`, `/hai`, `/hai/detail`, `/incidents`, `/filters` | **SILVER luồng ingest**: `fact_danh_gia_tieu_chi_chat_luong` · `fact_giam_sat_nhiem_khuan` · `fact_su_co_y_khoa` + 6 dim | Dựng lại 29/07/2026 theo spec 83 tiêu chí BYT (QĐ 6858/QĐ-BYT 2016). **BỎ SẠCH MOCK.** Ba widget neo theo BA KỲ KHÁC NHAU (quý / tháng / thời điểm) nên mỗi card mang nhãn kỳ riêng. Đã gỡ `/surgery-safety` — không consumer, và an toàn PTTT đã có ở `/api/v1/m04/stats-by-department` |
| M12 Patient Journey | `/journey/{patientid}`, `/customer-360` | mart_patient_journey | nhân khẩu ẩn danh (PII strip ở Bronze) |
| M14 Executive KPI | `/kpi-groups` (3/20 KPI: Mortality PTTT, ALOS, Cost per Patient) | mart_surgery_stats, mart_inpatient_los, mart_revenue_daily, mart_patient_flow_daily | |

## 2. Module MOCK hoàn toàn (không có nguồn trong HIS)

| Module | Lý do |
|---|---|
| M05 AI lâm sàng | Không có model/score AI trong HIS |
| M11 EMS 115 | Không có dữ liệu xe cấp cứu/GPS |
| M13 Ecosystem | Dữ liệu đối tác ngoài HIS |
| M15 AI Chatbot | Không có log hội thoại |
| M16 Runbook | Tài liệu vận hành, không phải dữ liệu HIS |
| M17 Digital Twin | Cần IoT/sensor |
| M18 Clinical Pathway | HIS không có bảng pathway compliance |
| M19 Population Health | Cần registry dân số ngoài viện |
| M20 Research | Không có dữ liệu nghiên cứu |
| M21 Multi-hospital | HIS test chỉ 1 cơ sở (`tb_dm_benhvien` là danh bạ toàn quốc, không phải cơ sở của mình) |

## 3. Card/section còn mock TRONG module đã có dữ liệu thật

Các thứ thuần **realtime/operational** mà HIS batch không ghi:
- Phòng khám đang chờ, triage P1/P2/P3 (M01), phòng mổ đang chạy (M04)
- BOR/giường realtime, sepsis alert (M02, Dashboard)
- Ca trực, CCHN hết hạn (M09)
- **M07: PO / vendor / cold-chain / thầu** — vẫn trả dữ liệu mẫu nhưng nay MỖI
  DÒNG mang cờ `_mock: true`, và front-end hiện nhãn "Dữ liệu mẫu" trên đúng 3 tab
  đó. Tab "Tồn kho" + 4 card KPI là số thật. (m03/m04 chọn cách bỏ sạch mock; M07
  giữ lại theo quyết định của chủ dự án, đổi lại phải gắn cờ.)

## 3b. Mart dược của partner — HAI BẢNG ĐANG RỖNG *(kiểm 28/07/2026 trên .60)*

| Bảng | Số dòng | Endpoint ăn theo |
|---|---|---|
| `mart_pharmacy_revenue` | 112 | `/api/v1/m07/pharmacy-revenue` — **chạy tốt** |
| `mart_inventory_status` | **0** | `/api/v1/m07/inventory-real` → trả `[]` |
| `mart_drug_consumption` | **0** | `/api/v1/m07/consumption` → trả `[]` |

Hai endpoint đó **không hỏng** — chúng trả rỗng vì nguồn rỗng. Trước đây mục 1 của
file này liệt kê cả ba là "có dữ liệu thật", nên không ai biết hai cái đã cạn từ
lúc nào. Cần hỏi lại bên partner về lịch build hai mart này.

⚠️ Dữ liệu của chúng **không join được** với `/inventory` mới: mart partner khoá
theo `medicineid` (số) và chỉ phơi `ten_thuoc`, còn danh mục của ta khoá
`ma_thuoc_vtyt` (`T0001`). Nối bằng TÊN là bẫy hiển nhiên — lệch một dấu cách là
ra hai mặt hàng. Vì thế số tồn ở `/inventory-real` **được phép khác** `/inventory`:
hai nguồn, hai danh mục, hai kỳ chốt. Đừng "sửa" cho chúng bằng nhau.
- Critical values chờ ack, sample pipeline (M03)
- DRG Costing + Profitability theo khoa (M06) — spec đánh Display = No, xem dưới
- NPS/App/Zalo (M12, M14)

**M06 đã ra khỏi danh sách này (30/07/2026).** Doanh thu, chu kỳ doanh thu (clean
claim / denial / days in A/R) và sai lệch RPA nay là số THẬT từ luồng ingest, không
còn mart partner nào. Ba thứ CÒN LẠI trong spec M06 vẫn chưa dựng, và đó là quyết
định chứ không phải nợ kỹ thuật:
  · **DRG Costing** (4 widget) — spec đánh Display = No và ghi "Đề xuất để lại":
    HIS đã khảo sát không có màn DRG nào, và chưa chốt được DRG grouper. Dựng bằng
    mock là dựng một hệ thống phân nhóm bệnh giả.
  · **Profitability theo khoa** — cũng Display = No: cần chi phí trực tiếp/gián tiếp
    theo khoa, mà chi phí gián tiếp nằm ở phần mềm kế toán NGOÀI HIS.
  · **AI Forecast EOD** — dự báo ML trên chuỗi thời gian, spec xếp ngoài phạm vi.
  Đầu vào của hai mục đầu đã có sẵn: `fact_chi_dinh_dich_vu` được nạp đầy đủ (chi
  phí phát sinh theo dịch vụ × ca), chỉ chưa endpoint nào đọc.

**M10 đã ra khỏi danh sách này (29/07/2026).** Sự cố y khoa, 83 tiêu chí BYT và
giám sát nhiễm khuẩn nay là số THẬT — nhưng qua đường NHẬP LIỆU, không phải suy từ
HIS: phòng QLCL và phòng KSNK nộp file theo kỳ, ingest nạp thẳng vào silver. Đó là
lý do M10 không có mart partner nào, khác mọi module khác trong mục 1. Card "Tỷ lệ
tiêu chí có dữ liệu tự động" của spec vẫn chưa dựng vì spec đánh dấu Display "No",
không phải vì thiếu nguồn — cột `nguon_du_lieu` đã có sẵn trong fact.

Muốn thật → cần nguồn mới (bảng HIS khác, CDC realtime, hoặc hệ thống ngoài).

## 4. Bẫy dữ liệu thật đã xử lý trong pipeline (xem `dim-fact-spec.md`)

1. Lab `createdate` NULL 100%, `testdate` rác 99.9% → ngày lấy qua servicedata.
2. CĐHA `ngaynhap` = ngày nhập liệu → TAT = `ngaytraketqua - ngaythuchien`.
3. Ngày `0001-01-01` thay NULL (medicinedata 37%, medicalrecord, bed...) → Silver nullify.
4. 670 bệnh án ra < vào → LOS chỉ tính khi ra ≥ vào, mart lọc 0–365 ngày.
5. 954 hóa đơn huỷ → loại khỏi mart_insurance_summary.
6. `dm_pttt_taibienid = 99` = không xác định → tai biến thật là 1..98.
