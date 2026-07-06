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
| M06 Tài chính | `/kpis` (2/4 card), `/revenue/breakdown`, `/revenue/daily`, `/profitability`, `/insurance-summary` | mart_revenue_* , mart_insurance_summary | insurance-summary đã loại phiếu huỷ |
| M07 Chuỗi cung ứng | `/kpis` (3/4 card), `/inventory-real`, `/pharmacy-revenue`, `/consumption` | dim_medicine, fact_inventory_snapshot, mart_inventory_status, mart_pharmacy_revenue, mart_drug_consumption | ngưỡng "sắp hết" tạm = 10 đơn vị |
| M08 Thiết bị | `/kpis` (1/5 card), `/equipment` | dim_equipment (1.028 máy) | MTBF/MTTR/PM cần log bảo trì — HIS không có |
| M09 Nhân sự | `/kpis` (1/4 card), `/workload` | dim_staff (731), mart_staff_workload | `isdanglamviec` = 0 toàn bộ trong HIS test → không đếm "đang làm việc" |
| M10 Chất lượng ATBN | `/kpis` (2/4 card), `/surgery-safety` | mart_surgery_stats | tai biến 3.043 + tử vong 971 ca PTTT; `istaibien` nội trú = 0 toàn bộ → không dùng |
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
- Ca trực, CCHN hết hạn (M09); PO/vendor/cold-chain/thầu (M07)
- Critical values chờ ack, sample pipeline (M03); RCM/DRG/RPA (M06)
- Sự cố y khoa IR/near-miss, tiêu chí BYT (M10); NPS/App/Zalo (M12, M14)

Muốn thật → cần nguồn mới (bảng HIS khác, CDC realtime, hoặc hệ thống ngoài).

## 4. Bẫy dữ liệu thật đã xử lý trong pipeline (xem `dim-fact-spec.md`)

1. Lab `createdate` NULL 100%, `testdate` rác 99.9% → ngày lấy qua servicedata.
2. CĐHA `ngaynhap` = ngày nhập liệu → TAT = `ngaytraketqua - ngaythuchien`.
3. Ngày `0001-01-01` thay NULL (medicinedata 37%, medicalrecord, bed...) → Silver nullify.
4. 670 bệnh án ra < vào → LOS chỉ tính khi ra ≥ vào, mart lọc 0–365 ngày.
5. 954 hóa đơn huỷ → loại khỏi mart_insurance_summary.
6. `dm_pttt_taibienid = 99` = không xác định → tai biến thật là 1..98.
