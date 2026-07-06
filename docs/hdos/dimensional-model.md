# HDOS — Mô hình chiều (Dimensions / Facts / Marts) cho 21 module

> Thiết kế star-schema cho warehouse phục vụ app **FOXAI HDOS v3.0** (21 module +
> Executive Dashboard). Nguồn: HIS Postgres `cloud_testsnbn_0604` (`processing/his/`).
> Nguyên tắc: **conformed dimensions** dùng chung cho mọi fact; mỗi mart nuôi 1–vài
> endpoint HDOS. Đưa về medallion Bronze → Silver → Gold như luồng Olist.

## 0. Reality check — module nào có nguồn thật, module nào không

Không phải cả 21 module đều có bảng giao dịch trong HIS này. Chia 3 tầng để **không
thiết kế fact cho thứ không có data**:

| Tầng | Ý nghĩa | Module |
|---|---|---|
| **A — có nguồn HIS trực tiếp**, build được ngay | Warehouse batch/CDC từ Postgres này | M01, M02, M03, M04, M06, M07, M09*, M10*, M12, M18, M19, M20, Dashboard |
| **B — một phần / cần nguồn phụ** | Có 1 phần trong HIS, phần còn lại cần IoT/tính toán | M05 (từ sinh tồn), M08 (danh mục máy có, RTLS/bảo trì cần IoT), M14 (tổng hợp từ mart khác), M21 (chỉ khi nhiều BV) |
| **C — KHÔNG có nguồn trong HIS**, không phải việc của warehouse batch | Real-time / external / ops → đi luồng streaming hoặc API riêng | M11 (GPS xe 115), M13 (API traffic, wearable), M15 (chatbot), M16 (runbook ops), M17 (digital twin IoT) |

> Doc này thiết kế đầy đủ Tầng A + B. Tầng C chỉ ghi **nguồn nên dùng** (không phải
> dim/fact từ Postgres) để bạn biết ranh giới.

---

## 1. Conformed dimensions (xương sống — dùng chung mọi fact)

Đây là các chiều **chia sẻ** — build 1 lần, mọi fact join vào. Đúng tinh thần Kimball:
fact khác nhau nhưng cùng `dim_date`, `dim_patient`, `dim_department`... thì mới
"drill across" được giữa các module.

| Dim | Nguồn HIS | Dòng | Khóa tự nhiên | Ghi chú |
|---|---|---|---|---|
| `dim_date` | sinh | — | date_key | năm/quý/tháng/tuần/thứ, cờ cuối tuần, ngày lễ |
| `dim_time` | sinh | 1440 | minute_key | cho báo cáo theo giờ (M06 revenue/hourly, M01 luồng BN) |
| `dim_patient` | `tb_patientrecord` (+ `tb_patientrecord_identity`) | 38.734 | **`patientid`** | người thật. **KHÁC** `patientrecordid` (=1 lượt khám) |
| `dim_department` | `tb_department` | 37 | departmentid | khoa/phòng ban |
| `dim_room` | (từ FK `roomid`) | — | roomid | phòng khám/buồng bệnh |
| `dim_staff` | `tb_nhanvien` | 731 | userid | bác sĩ/điều dưỡng/nhân viên |
| `dim_service` | `tb_dm_05_danhmucdichvu` | 4.473 | serviceid | danh mục dịch vụ; có `...group` để cuộn nhóm |
| `dim_medicine` | `tb_dm_03_danhmucthuoc` | 632 | thuocid | + hoạt chất (`tb_medicine_hoatchat`), hãng SX |
| `dim_material` | `tb_dm_04_danhmucvattu` | 85 | vattuid | vật tư y tế |
| `dim_equipment` | `tb_dm_06_danhmucmayte` | 1.028 | maytid | máy/thiết bị (M08) |
| `dim_service_object` | `tb_dm_serviceobject` | 10 | dm_serviceobjectid | **đối tượng: BHYT / viện phí / dịch vụ / miễn phí** — chiều vàng của tài chính |
| `dim_billaccount_group` | `tb_dm_billaccount_group` | 27 | dm_billaccount_groupid | nhóm tài khoản kế toán |
| `dim_diagnosis` | `tb_dm_icd10` (+ `tb_dm_icd9`) | 12.249 | icd10 code | chẩn đoán; cuộn theo chương/khối ICD |
| `dim_patient_type` | `dm_patientrecordtype` (FK trong patientrecord) | — | typeid | nội trú / ngoại trú / cấp cứu |
| `dim_hospital` | `tb_dm_benhvien` (LỌC LẠI) | 13.203 | benhvienid | **Bẫy**: đây là danh bạ BV toàn quốc (cho tuyến/chuyển viện), KHÔNG phải "các BV của bạn". Lọc trước khi dùng cho M21 |

---

## 2. Facts (theo domain nghiệp vụ)

Grain = "1 dòng nghĩa là gì". Chọn sai grain là hỏng cả mô hình.

| Fact | Nguồn | Grain (1 dòng =) | Measures chính | Nuôi module |
|---|---|---|---|---|
| `fact_patient_visit` | `tb_patientrecord` | **1 lượt khám** (header) | tongchiphi, tongbhyt, tongbenhnhan, tongnguonkhac, tongdathu; degenerate: đúng/trái tuyến, nội/ngoại trú | Dashboard, M01, M12 |
| `fact_medical_record` | `tb_medicalrecord` | **1 đợt điều trị / bệnh án** | ngày vào/ra, số ngày nằm, khoa, chẩn đoán ra viện | M02, M18 |
| `fact_service_order` | `tb_servicedata` (2.7M) / `tb_treatment` | **1 chỉ định dịch vụ** | thời điểm chỉ định/thực hiện, TAT (turnaround), trạng thái | M01, M03, M18 |
| `fact_service_invoice` | `tb_serviceinvoice` (427k) | **1 dòng dịch vụ trên hóa đơn** | soluong, dongia, sotiendathu, miengiam, tongbhyt, vat0/vat5/bhyt | M06 |
| `fact_lab_result` | `tb_instrumentresultdata` (1.4M) | **1 kết quả xét nghiệm** (1 chỉ số) | giá trị, cờ bất thường/critical, TAT | M03 (lab), M05 |
| `fact_imaging_order` | `tb_servicedata_cdha` (60k) | **1 ca CĐHA** | loại (X-quang/CT/MRI/SÂ), thời gian, có AI đọc? | M03 (radiology) |
| `fact_surgery` | `tb_servicedata_pttt` (62k) | **1 ca phẫu thuật/thủ thuật** | loại PT, phòng mổ, kíp mổ, thời lượng | M04 |
| `fact_bed_stay` | `tb_servicedata_bed` (58k) | **1 lượt sử dụng giường** | ngày vào/ra giường, số ngày, khoa | M02 |
| `fact_medicine_dispense` | `tb_medicinedata` (841k) | **1 dòng cấp phát thuốc** | số lượng, liều, đường dùng | M07, M05 (tương tác thuốc) |
| `fact_medicine_bill` | `tb_medicinebill` (300k) | **1 dòng thuốc/vật tư trên hóa đơn** | số lượng, đơn giá, thành tiền, phần BHYT | M06, M07 |
| `fact_inventory_snapshot` | `tb_medicinestore` (4k) + `_kiemke` | **tồn kho 1 thuốc tại 1 thời điểm** (snapshot) | số tồn, cận date, điểm đặt lại | M07 |
| `fact_staff_activity` | `tb_nhanvienactivity` (226k) | **1 hoạt động nhân viên** | loại việc, thời điểm, khoa | M09 |
| `fact_einvoice` | `tb_invoice` (87k) | **1 hóa đơn điện tử** (header) | tổng tiền, phát hành, trạng thái | M06 |

**Bẫy grain (quan trọng nhất):** `tongchiphi` xuất hiện ở **3 cấp** — bệnh án
(`tb_medicalrecord`), lượt khám (`tb_patientrecord`), và tổng các line
(`tb_serviceinvoice`). Doanh thu tổng lấy **một** cấp (khuyến nghị header
`fact_patient_visit`); doanh thu chi tiết theo dịch vụ lấy line
(`fact_service_invoice`). **Cộng nhiều cấp = tính đôi.**

---

## 3. Marts — mỗi module một cụm

Mart = bảng mỏng đã tổng hợp, nuôi thẳng endpoint HDOS. Cột `Nguồn` = fact/dim ở trên.

### Executive Dashboard  `/api/v1/dashboard`
- `mart_exec_kpi_daily` — lượt khám, doanh thu, công suất giường, BN nội trú/ngày ← fact_patient_visit + fact_bed_stay
- `mart_bed_occupancy` — % công suất giường theo khoa ← fact_bed_stay + dim_department
- `mart_revenue_daily` — doanh thu/ngày (tách BHYT/viện phí) ← fact_service_invoice + dim_service_object
- `mart_patient_flow_hourly` — lượt khám theo giờ ← fact_service_order + dim_time

### M01 Khám chữa bệnh  `/m01`
- `mart_clinic_room_load` — tải theo phòng khám (đang chờ/đã khám) ← fact_service_order + dim_room
- `mart_patient_flow_daily` — số lượt + số BN duy nhất (`count(distinct patientid)`) ← fact_patient_visit
- `mart_emergency_triage` — ca cấp cứu theo mức phân loại P1..P5 ← fact_patient_visit (lọc type cấp cứu)

### M02 Giường & Nội trú  `/m02`
- `mart_bed_status` — trạng thái từng giường theo khoa ← fact_bed_stay
- `mart_inpatient_los` — số ngày nằm viện TB (LOS) theo khoa/chẩn đoán ← fact_medical_record + dim_diagnosis
- `mart_inpatient_census` — sĩ số nội trú theo ngày ← fact_bed_stay

### M03 Cận lâm sàng  `/m03`
- `mart_lab_kpi` — số XN, TAT trung bình, % critical ← fact_lab_result
- `mart_lab_critical` — danh sách kết quả nguy hiểm chưa xử lý ← fact_lab_result (cờ critical)
- `mart_radiology_kpi` — số ca CĐHA theo loại, thời gian trả KQ ← fact_imaging_order
- `mart_ai_flags` — ca có AI gắn cờ (nếu có cột AI) ← fact_imaging_order / fact_lab_result

### M04 Phẫu thuật & Gây mê  `/m04`
- `mart_or_utilization` — công suất phòng mổ ← fact_surgery + dim_room
- `mart_surgery_active` — ca đang mổ ← fact_surgery (trạng thái)
- `mart_surgery_stats` — số ca/loại PT/thời lượng TB ← fact_surgery + dim_service

### M05 AI Lâm sàng  *(Tầng B — suy ra từ sinh tồn)*
- `mart_news2` — điểm cảnh báo sớm NEWS2 từ `tb_medicalrecord_chucnangsong` (mạch/HA/SpO2/nhiệt độ)
- `mart_sepsis_bundle` — sàng lọc nhiễm khuẩn huyết từ sinh tồn + XN ← fact_lab_result
- `mart_drug_interaction` — cảnh báo tương tác ← fact_medicine_dispense + `tb_medicinetuongtac`

### M06 Tài chính  `/m06`  *(module lõi — nhiều mart nhất)*
- `mart_revenue_hourly` — doanh thu theo giờ ← fact_service_invoice + dim_time
- `mart_revenue_by_department` — doanh thu/lợi nhuận theo khoa ← fact_service_invoice + dim_department
- `mart_revenue_by_service_object` — **cơ cấu BHYT vs viện phí vs dịch vụ** ← + dim_service_object
- `mart_revenue_by_service_group` — top nhóm dịch vụ ← + dim_service
- `mart_insurance_claims` — tổng đề nghị BHYT vs được duyệt ← fact_service_invoice (tongbhyt) + `tb_duyetbhyt`
- `mart_billing_alerts` — hóa đơn treo/chưa thu ← fact_service_invoice (huyphieu_status, sotiencanthu)

### M07 Chuỗi cung ứng  `/m07`
- `mart_inventory_status` — tồn kho, cảnh báo hết/cận date ← fact_inventory_snapshot
- `mart_pharmacy_revenue` — doanh thu thuốc/vật tư ← fact_medicine_bill
- `mart_tender` — thuốc theo gói thầu ← `tb_medicinethau`
- `mart_consumption` — tiêu hao thuốc theo khoa ← fact_medicine_dispense + dim_department

### M08 Tài sản & Thiết bị  *(Tầng B)*
- `mart_equipment_lifecycle` — máy theo tuổi/tình trạng ← dim_equipment
- `mart_maintenance` / `mart_rtls` — **cần IoT/RTLS**, không có trong HIS → nguồn phụ

### M09 Nhân sự  `/m09`  *(Tầng A một phần)*
- `mart_staff_roster` — nhân sự theo khoa/trạng thái ← dim_staff + fact_staff_activity
- `mart_staff_workload` — khối lượng việc theo người ← fact_staff_activity
- `mart_credentials_expiring` / `mart_payroll` — **cần HR/payroll riêng** (không có trong HIS lâm sàng)

### M10 Chất lượng & An toàn BN  `/m10`  *(Tầng A một phần)*
- `mart_hai` — nhiễm khuẩn bệnh viện ← fact_medical_record + fact_lab_result (cấy khuẩn `..._khangsinh`)
- `mart_byt_criteria` — bộ tiêu chí BYT ← tổng hợp nhiều fact
- `mart_incidents` — **sự cố y khoa cần bảng report riêng** (một phần Tầng C)

### M12 Patient Journey  `/m12`
- `mart_journey_stages` — thời gian từng chặng (tiếp đón→khám→CLS→thu ngân→ra về) ← fact_service_order (chênh timestamp giữa các chặng)
- `mart_customer_360` — 1 BN: mọi lượt khám/chi phí/chẩn đoán ← fact_patient_visit theo `patientid`
- `mart_channels` / `mart_nps` — **kênh & NPS cần khảo sát riêng** (nguồn phụ)

### M14 Executive KPI  `/m14`  *(Tầng B — tổng hợp)*
- `mart_kpi_groups` — gom KPI từ các mart khác (tài chính, lâm sàng, vận hành) — **không có fact riêng**, là view trên marts

### M18 Clinical Pathway  `/m18`
- `mart_pathway_compliance` — tuân thủ phác đồ theo nhóm bệnh ← fact_service_order + dim_diagnosis
- `mart_pathway_outcomes` — kết quả điều trị theo phác đồ ← fact_medical_record

### M19 Population Health  `/m19`
- `mart_registries` — sổ bộ bệnh mạn (ĐTĐ, THA...) theo ICD ← fact_medical_record + dim_diagnosis
- `mart_risk_stratification` — phân tầng nguy cơ BN ← fact_patient_visit + fact_lab_result
- `mart_epidemiology` — dịch tễ theo chẩn đoán/thời gian/địa bàn ← + dim_date + dim_patient (địa chỉ)

### M20 Research  `/m20`
- `mart_cohort` — lọc quần thể nghiên cứu theo tiêu chí (chẩn đoán/tuổi/XN) ← join nhiều fact theo `patientid`
- `mart_trial_revenue` — doanh thu nghiên cứu ← fact_service_invoice (lọc đối tượng NC)

### M21 Multi-Hospital  `/m21`  *(Tầng B — chỉ khi có nhiều cơ sở)*
- `mart_hospital_benchmark` — so sánh KPI giữa các BV ← mọi mart + dim_hospital
- `mart_transfers` — chuyển viện giữa tuyến ← fact_patient_visit (noichuyendenid)

### Tầng C — KHÔNG thiết kế dim/fact ở đây (nguồn khác)
- **M11 EMS 115**: vị trí GPS xe cứu thương → **streaming (Kafka)**, không phải batch HIS.
- **M13 Ecosystem**: API traffic, wearable, cổng chính phủ → **log/telemetry riêng**.
- **M15 AI Chatbot**: hội thoại → **app/LLM riêng**, không phải warehouse.
- **M16 Runbook**: sự cố vận hành IT → **hệ ITSM/monitoring**.
- **M17 Digital Twin**: mô phỏng real-time sàn/thiết bị → **IoT/RTLS stream**.

---

## 4. Bẫy tổng hợp (đọc trước khi code)

1. **Tiền là kiểu float** trong HIS → `sum()` ra đuôi lẻ (`218191768.38...`). Cast
   `numeric`/`round` ngay ở Silver.
2. **`patientrecordid` (lượt khám) ≠ `patientid` (người)** — y hệt Olist `customer_id`
   vs `customer_unique_id`. Fact join theo `patientrecordid`; đếm người `distinct patientid`.
3. **Đừng cộng chồng grain** — `tongchiphi` có ở 3 cấp (bệnh án/lượt khám/line). Chọn 1.
4. **`dm_serviceobject` là chiều vàng** — mọi báo cáo tài chính BV slice theo BHYT/viện
   phí/dịch vụ. Không bao giờ bỏ.
5. **`tb_dm_benhvien` 13k dòng = danh bạ BV toàn quốc**, không phải cơ sở của bạn. Lọc.
6. **Bảng khổng lồ** (`tb_servicedata` 2.7M, `tb_instrumentresultdata` 1.4M,
   `tb_mediboxlog*` 5.9M) → **bắt buộc CDC/incremental**, đừng full-load mỗi lần.
   `tb_mediboxlog*` là log tài liệu/ký số — cân nhắc CÓ CẦN đưa vào warehouse không.
7. **Snapshot vs transaction**: `fact_inventory_snapshot` là periodic snapshot (tồn kho
   cuối ngày), grain khác hẳn fact giao dịch — đừng trộn.

---

## 5. Thứ tự build đề xuất (bám nhịp Olist medallion)

1. **Conformed dims trước** (mục 1) — đặc biệt date/patient/department/service/service_object.
2. **Domain tài chính trước** (M06 + Dashboard revenue): `fact_service_invoice` +
   `fact_medicine_bill` → marts doanh thu. Đây là phần giá trị nhất, nguồn sạch nhất.
3. **Domain lâm sàng**: visit → service_order → lab/imaging/surgery/bed.
4. **Ingest**: bảng nhỏ (dims) batch được; bảng lớn (servicedata, instrumentresult,
   serviceinvoice) đi **CDC** như `sellers` của Olist (Postgres→Debezium→Kafka→Flink).
5. Marts Tầng B/C để sau, khi đã có nguồn phụ.
