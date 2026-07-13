# Danh mục Gold (Polaris) + Cách test CDC

Tài liệu tra cứu cho **mọi người trong nhóm**: gold có những bảng nào, mỗi bảng bao nhiêu
dòng, khoá là gì, ai đang dùng — và CDC test thế nào.

> Mọi con số dưới đây **đo thật từ Trino ngày 2026-07-13**, không phải chép từ thiết kế.
> Cách tự đo lại: [mục 8](#8-tự-đo-lại-đừng-tin-tài-liệu-hãy-tin-trino).

Tài liệu liên quan: [polaris-partner-gold.md](polaris-partner-gold.md) (kết nối & rollback) ·
[dim-fact-spec.md](dim-fact-spec.md) (spec cột & bẫy dữ liệu) ·
[cdc-runbook.md](cdc-runbook.md) (vận hành CDC).

---

## 1. Gold nằm ở đâu

Gold **không nằm trên hệ thống của mình**. Nó là catalog của partner, đọc qua Apache Polaris:

```
  Trino (192.168.100.60:8080)
    ├── catalog `polaris`  → gold của PARTNER   (35 bảng, namespace hdos_dw)   ← tài liệu này
    └── catalog `iceberg`  → bronze/silver/CDC của MÌNH (hdos_bronze, hdos_silver, hdos_gold)
```

| | |
|---|---|
| Catalog Trino | `polaris` |
| Namespace / schema | `hdos_dw` |
| Polaris REST | `http://192.168.100.66:8181/api/catalog` (OAuth2) |
| Dữ liệu (parquet) | MinIO partner `192.168.100.66:9001`, bucket `s3://gold/rest/hdos_dw/` |

Cách gọi đầy đủ trong SQL: **`polaris.hdos_dw.<tên_bảng>`**

⚠️ Gold local (`iceberg.hdos_gold`) **vẫn còn** và pipeline batch vẫn ghi vào đó. Hai bản
là **độc lập**, có thể lệch nhau. API đọc partner, dbt test local — xem mục 9 của
[polaris-partner-gold.md](polaris-partner-gold.md).

---

## 2. Thống kê tổng quan

| Loại | Số bảng | Tổng số dòng |
|---|--:|--:|
| `dim_*` — bảng chiều | **9** | 45.992 |
| `fact_*` — bảng sự kiện | **12** | 6.210.789 |
| `mart_*` — bảng tổng hợp sẵn | **14** | 39.726 |
| **Tổng** | **35** | **~6,3 triệu** |

**Phạm vi dữ liệu:** hầu hết fact/mart trải từ **2025-09-15 → 2026-06-11** (≈ 9 tháng, 270
ngày trong `dim_date`). Riêng `fact_service_order` có đuôi lịch sử kéo về tận **2022-01-17**.

⚠️ **Dữ liệu HIS dừng ở ~2026-06** — đây KHÔNG phải realtime. Đừng bao giờ viết "hôm nay"
trên dashboard; luôn gắn mốc `census_date`. Và **ngày mới nhất luôn bị cắt giữa chừng** →
khi tính census phải loại `max(date_key)` ra.

---

## 3. Bảng chiều — `dim_*` (9 bảng)

Mô tả *"cái gì / ai / ở đâu"*. Dùng để JOIN vào fact lấy tên thay vì ID.

| Bảng | Số dòng | Cột | Khoá | Nội dung |
|---|--:|--:|---|---|
| `dim_date` | 270 | 8 | `date_key` | Lịch: năm, quý, tháng, tuần, thứ, cuối tuần |
| `dim_department` | 37 | 5 | `departmentid` | Khoa/phòng + `so_giuong` (dùng tính BOR) |
| `dim_diagnosis` | 12.249 | 6 | `icd10` | Danh mục ICD-10: tên bệnh, chương, nhóm, DRG, cờ ung thư |
| `dim_equipment` | 1.028 | 12 | `equipmentid` | Thiết bị: tên, mã máy, hãng, nước SX, hạn kiểm định |
| `dim_medicine` | 632 | 8 | `medicineid` | Danh mục thuốc: tên, hoạt chất, ĐVT, đơn giá, giá BHYT ⚠️ xem mục 6 |
| `dim_patient` | 26.562 | 3 | `patientid` | **Chỉ 3 cột** — `loai_ho_so_id`, `lan_kham_gan_nhat`. Không có PII. |
| `dim_service` | 4.473 | 6 | `serviceid` | Danh mục dịch vụ: mã BHYT, tên, nhóm, đơn giá |
| `dim_service_object` | 10 | 3 | `dm_serviceobjectid` | Đối tượng thanh toán (BHYT / viện phí / dịch vụ…) + VAT |
| `dim_staff` | 731 | 7 | `userid` | Nhân viên: mã, họ tên, chức vụ, khoa, còn làm việc |

**Lưu ý `dim_patient` cố tình nghèo nàn:** họ tên, CMND/CCCD, điện thoại, địa chỉ, tiền sử
bệnh **đều bị loại**. Muốn đếm bệnh nhân hiện tại thì dùng bảng CDC bên catalog local
(`iceberg.hdos_bronze.patient_cdc`), không phải bảng này.

---

## 4. Bảng sự kiện — `fact_*` (12 bảng)

Mô tả *"chuyện gì đã xảy ra"*. Đây là nơi chứa gần như toàn bộ 6,2 triệu dòng.

| Bảng | Số dòng | Cột | Hạt (1 dòng = ?) | Khoá chính |
|---|--:|--:|---|---|
| `fact_service_order` | **2.712.729** | 20 | 1 **chỉ định dịch vụ** | `servicedataid` |
| `fact_lab_result` | **1.421.856** | 12 | 1 **kết quả xét nghiệm** (1 chỉ số) | `instrumentresultdataid` |
| `fact_medicine_dispense` | **841.143** | 12 | 1 **dòng thuốc xuất** | `medicinedataid` |
| `fact_service_invoice` | 427.416 | 21 | 1 **dòng hoá đơn dịch vụ** | `serviceinvoiceid` |
| `fact_medicine_bill` | 300.871 | 13 | 1 **đơn thuốc** (phiếu) | `medicinebillid` |
| `fact_staff_activity` | 226.132 | 9 | 1 **hoạt động của NV** | `nhanvienactivityid` |
| `fact_imaging_order` | 60.497 | 10 | 1 **ca CĐHA** | `servicedata_cdhaid` |
| `fact_surgery` | 62.458 | 16 | 1 **ca phẫu thuật/thủ thuật** | `servicedata_ptttid` |
| `fact_bed_stay` | 58.810 | 10 | 1 **lần nằm giường** ⚠️ | `servicedata_bedid` |
| `fact_medical_record` | 56.135 | 15 | 1 **đợt điều trị nội trú** | `medicalrecordid` |
| `fact_patient_visit` | 38.728 | 12 | 1 **lượt khám** | `patientrecordid` |
| `fact_inventory_snapshot` | 4.014 | 9 | 1 **dòng tồn kho** theo kho/thuốc | `medicinestoreid` |

### ⚠️ Ba cái bẫy phải biết trước khi query fact

**1. `fact_bed_stay` KHÔNG phải 1 dòng / 1 bệnh nhân.** Nó là 1 dòng / **1 lần nằm giường** —
bệnh nhân chuyển giường, chuyển khoa là sinh dòng mới. Trung bình **5,2 dòng mỗi bệnh
nhân**. Dùng `count(*)` để tính công suất giường sẽ ra BOR **125–146%** (vượt cả số giường
thật). Phải dùng `count(DISTINCT patientrecordid)`.

**2. `ngayra IS NULL` KHÔNG có nghĩa là "đang nằm viện".** Có 81/58.810 dòng mà `ngayra`
NULL **và `ngayvao` cũng NULL** — đó là bản ghi rác. Lọc theo đó ra BOR 10%, sai hoàn toàn.
Muốn biết ai đang nằm viện phải tính **census**: có mặt tại thời điểm D.

**3. Ngày mới nhất luôn thiếu dữ liệu.** `max(date_key)` bị cắt giữa chừng (census tụt còn
~50% so với các ngày trước). Luôn lấy **ngày đầy đủ gần nhất** = max(date_key) *loại trừ
chính nó*.

Chi tiết đầy đủ + các bẫy dữ liệu HIS khác (ngày `0001-01-01`, `createdate` NULL…) xem
[dim-fact-spec.md](dim-fact-spec.md).

---

## 5. Bảng tổng hợp — `mart_*` (14 bảng)

Đã `GROUP BY` sẵn cho dashboard/API. Nhỏ, đọc nhanh, **dùng cái này thay vì tự tổng hợp lại từ fact**.

| Bảng | Số dòng | Trả lời câu hỏi | Dùng ở |
|---|--:|---|---|
| `mart_patient_journey` | 38.728 | Hành trình 1 lượt khám: chi phí, số chỉ định, có nội trú/phẫu thuật/đơn thuốc | M12 |
| `mart_staff_workload` | 295 | Nhân viên nào làm bao nhiêu hoạt động / bao nhiêu phút | M09 |
| `mart_patient_flow_daily` | 149 | Số lượt khám & số bệnh nhân **theo ngày** | Dashboard |
| `mart_radiology_kpi` | 149 | Số ca CĐHA/ngày + thời gian trả KQ trung bình | M08 |
| `mart_lab_kpi` | 117 | Số xét nghiệm/ngày + TAT trung bình (phút) | M06 |
| `mart_revenue_daily` | 115 | Doanh thu theo ngày: tổng / phần BHYT / phần BN | Dashboard |
| `mart_pharmacy_revenue` | 112 | Số phiếu + doanh thu thuốc theo ngày | M05 |
| `mart_revenue_by_department` | 19 | Doanh thu theo **khoa** | Dashboard |
| `mart_inpatient_los` | 16 | Số đợt điều trị + **LOS trung bình** theo khoa | Dashboard |
| `mart_surgery_stats` | 15 | Số ca mổ, phút mổ TB, tai biến, tử vong — theo khoa | M10 |
| `mart_revenue_by_service_object` | 7 | Doanh thu theo **đối tượng** (BHYT/viện phí/DV) | Dashboard |
| `mart_insurance_summary` | 4 | Tổng chi phí / BHYT / đã thu theo đối tượng | M11 |
| `mart_drug_consumption` | **0** ❌ | Thuốc nào tiêu thụ nhiều nhất | M04 — **HỎNG** |
| `mart_inventory_status` | **0** ❌ | Tồn kho thuốc | M07 — **HỎNG** |

---

## 6. ❌ Hai mart đang RỖNG — nguyên nhân đã tìm ra

`mart_drug_consumption` và `mart_inventory_status` đều có **0 dòng**, và **rỗng ở cả gold
partner lẫn gold local** → đây không phải lỗi partner, mà là **bug trong mô hình chiều của
mình**.

**Nguyên nhân:** hai mart này JOIN fact với `dim_medicine` theo `medicineid`, nhưng hai
miền khoá **không giao nhau một giá trị nào**:

| | `medicineid` nhỏ nhất | lớn nhất | số giá trị phân biệt |
|---|--:|--:|--:|
| `dim_medicine` | 165 | 3.852 | 632 |
| `fact_medicine_dispense` | 6.929 | 56.151 | 3.725 |
| `fact_inventory_snapshot` | 10.631 | 56.151 | 2.261 |

Hai dải số **rời nhau hoàn toàn** → `JOIN ... ON f.medicineid = m.medicineid` trả về **0 dòng**,
nên mart rỗng. (Không phải do NULL: `fact_medicine_dispense` có 0 dòng `medicineid IS NULL`.)

**Vì sao lệch:** `dim_medicine` được dựng từ `dm_medicine.dm_03_danhmucthuocid` — tức ID của
**danh mục thuốc**. Còn `fact.medicineid` lấy thẳng từ `medicinedata.medicineid` — ID của một
bảng **khác** (thuốc theo lô/kho trong HIS). Hai thứ này là hai thực thể khác nhau, không
phải cùng một khoá.

**Ảnh hưởng:** module **M04 (tiêu thụ thuốc)** và **M07 (tồn kho)** trên API không có dữ liệu
thật — chúng rơi về giá trị mock. Dữ liệu gốc thì vẫn còn nguyên (841.143 dòng xuất thuốc,
tổng tồn kho 39,7 triệu đơn vị) — chỉ là **không nối được sang tên thuốc**.

**Hướng sửa** (chưa làm): tìm bảng HIS mà `medicinedata.medicineid` thực sự trỏ tới, rồi hoặc
(a) dựng `dim_medicine` từ đúng bảng đó, hoặc (b) thêm bảng bắc cầu lô-thuốc → danh-mục-thuốc.
Cần đối chiếu với HIS trước khi sửa — đừng đoán.

---

## 7. Bảng CDC (không thuộc Polaris)

| Bảng | Catalog | Số dòng | Nguồn |
|---|---|--:|---|
| `iceberg.hdos_bronze.patient_cdc` | **local**, không phải Polaris | 16.147 | HIS `tb_patient`, realtime qua Debezium → Kafka → Flink |

Đây là bảng **duy nhất chảy realtime**. Partner không có bronze, nên card "Tổng bệnh nhân"
trên dashboard đọc từ catalog `iceberg` local, **không phải** từ `polaris`.

Chỉ **20/129 cột** được stream — toàn bộ PII (họ tên, CMND/CCCD, điện thoại, email, địa chỉ,
tiền sử bệnh, dị ứng) bị **chặn tại Debezium**, không bao giờ chạm Kafka hay Iceberg.

Bảng là **mirror trạng thái hiện tại** (upsert theo `patientid`), không phải log thay đổi →
UPDATE cùng 1 bệnh nhân 10 lần vẫn chỉ có 1 dòng.

---

## 8. Tự đo lại — đừng tin tài liệu, hãy tin Trino

Số trong tài liệu sẽ cũ đi. Cách lấy số mới:

**Trên server `.60`:**

```bash
make trino                                        # mở Trino CLI
```

```sql
SHOW TABLES FROM polaris.hdos_dw;                 -- phải ra 35 bảng
SELECT count(*) FROM polaris.hdos_dw.dim_department;
DESCRIBE polaris.hdos_dw.fact_bed_stay;           -- xem cột
```

**Từ máy dev (không SSH được — query qua HTTP):**

```bash
curl -s -X POST http://192.168.100.60:8080/v1/statement \
  -H 'X-Trino-User: yourname' \
  -d 'SELECT count(*) FROM polaris.hdos_dw.fact_patient_visit'
# → trả JSON có nextUri; GET tiếp nextUri tới khi hết để lấy "data"
```

**Liệt kê toàn bộ cột của mọi bảng trong một câu:**

```sql
SELECT table_name, column_name, data_type
FROM polaris.information_schema.columns
WHERE table_schema = 'hdos_dw'
ORDER BY table_name, ordinal_position;
```

Nếu `SHOW CATALOGS` **không có `polaris`** → Trino chưa nạp catalog. Soi từng tầng (mạng →
OAuth2 → control plane → data plane) theo mục 7 của
[polaris-partner-gold.md](polaris-partner-gold.md).

---

## 9. Test CDC

CDC là phần **dễ tưởng là chạy trong khi thực ra đã chết**. Mục này cho bạn cách tự kiểm chứng.

Giải thích cơ chế đầy đủ (vì sao cần `wal_level=logical`, `REPLICA IDENTITY FULL`, heartbeat…):
[cdc-how-it-works.md](cdc-how-it-works.md). Vận hành bật/tắt/reset: [cdc-runbook.md](cdc-runbook.md).

### 9.1 Trước khi test — 4 dòng phải xanh

```bash
make hdos-cdc-status                              # connector RUNNING + task RUNNING
docker exec flink-jobmanager flink list           # job hdos-patient-cdc-bronze RUNNING
make hdos-cdc-count                               # ra số (hiện tại 16147)
```

```sql
-- trên HIS (192.168.100.67): slot phải active, wal_lag phải NHỎ
SELECT slot_name, active,
       pg_size_pretty(pg_wal_lsn_diff(pg_current_wal_lsn(), restart_lsn)) AS wal_lag
FROM pg_replication_slots;
```

### 9.2 Luật vàng: **đợi 60–90 giây**

Iceberg **chỉ commit khi Flink checkpoint xong**, và checkpoint chạy **mỗi 60 giây**. Đếm
ngay sau khi submit job thì **luôn ra 0**. **Đó không phải lỗi.** Cứ đợi.

### 9.3 Chuẩn bị 2 cửa sổ

```bash
# Cửa sổ A — HIS (nguồn). Creds lấy từ .env (gitignored), ĐỪNG hardcode vào tài liệu:
#   HIS_JDBC_URL / HIS_USER / HIS_PASSWORD
source .env
psql "postgresql://$HIS_USER:$HIS_PASSWORD@192.168.100.67:5432/ehchis_0604"

# Cửa sổ B — Trino (đích), trên .60
make trino
```

---

### Test 1 — UPDATE  ⭐ quan trọng nhất

Đây là kịch bản **đã từng giết job**. Nó kiểm chứng `REPLICA IDENTITY FULL`.

**A (HIS):**
```sql
SELECT patientid, patientcode, version FROM tb_patient WHERE patientid = 307331;
UPDATE tb_patient SET version = now() WHERE patientid = 307331;
SELECT version FROM tb_patient WHERE patientid = 307331;   -- ghi lại giá trị này
```

**Đợi 60–90s. B (Trino):**
```sql
SELECT patientid, version FROM iceberg.hdos_bronze.patient_cdc WHERE patientid = 307331;
SELECT count(*) FROM iceberg.hdos_bronze.patient_cdc;
```

| Kỳ vọng | Ý nghĩa |
|---|---|
| `version` khớp giá trị bên HIS | ✅ streaming chạy |
| `count` **không đổi** (không tăng 1) | ✅ upsert theo PK đúng — không append trùng |
| Flink job vẫn RUNNING | ✅ nuốt được UPDATE, trường `before` có mặt |

**Nếu Flink job chết** → gần như chắc chắn `REPLICA IDENTITY` bị đổi về `DEFAULT`:
```sql
SELECT relreplident FROM pg_class WHERE relname = 'tb_patient';   -- PHẢI là 'f'
```

> Cảnh báo: **snapshot chạy ngon KHÔNG chứng minh CDC chạy.** Snapshot toàn INSERT
> (không cần `before`). Job thường chết ở **UPDATE đầu tiên**. Nên test này là bắt buộc.

---

### Test 2 — INSERT (bệnh nhân mới)

⚠️ Test này **ghi thật vào HIS**. Dùng `patientcode` dễ nhận biết để còn dọn.

**A (HIS):**
```sql
INSERT INTO tb_patient (patientid, patientcode, birthdayyear, dm_gioitinhid, version)
VALUES (999999001, 'TEST-CDC-001', 1990, 1, now());
```

**Đợi 60–90s. B (Trino):**
```sql
SELECT patientid, patientcode FROM iceberg.hdos_bronze.patient_cdc WHERE patientid = 999999001;
SELECT count(*) FROM iceberg.hdos_bronze.patient_cdc;   -- phải TĂNG đúng 1
```

| Kỳ vọng | Ý nghĩa |
|---|---|
| Thấy dòng `TEST-CDC-001` | ✅ INSERT chảy về |
| `count` tăng **đúng 1** | ✅ dòng mới thật, không phải upsert nhầm |

---

### Test 3 — DELETE  ⚠️ CHƯA ĐƯỢC KIỂM CHỨNG

**Chỉ xoá dòng test bạn vừa tạo ở Test 2. Tuyệt đối không xoá bệnh nhân thật.**

**A (HIS):**
```sql
DELETE FROM tb_patient WHERE patientid = 999999001;
```

**Đợi 60–90s. B (Trino):**
```sql
SELECT count(*) FROM iceberg.hdos_bronze.patient_cdc WHERE patientid = 999999001;  -- 0?
```

Về lý thuyết Debezium phát `op=d` → Flink dựng `-D` → Iceberg upsert xoá dòng. Nhưng
connector đang đặt `tombstones.on.delete = false`, nên **hành vi thật chưa ai kiểm chứng**.
Nếu dòng **không** bị xoá — đó là phát hiện thật, báo lại cho nhóm.

---

### 9.4 Bảng tra lỗi (những lỗi đã thực sự gặp)

| Triệu chứng | Nguyên nhân | Xử lý |
|---|---|---|
| `count` = 0 ngay sau submit Flink | Chưa qua checkpoint đầu (60s) | **Đợi.** Không phải lỗi. |
| Job chết: `The "before" field of UPDATE message is null` | `REPLICA IDENTITY` = default | `ALTER TABLE tb_patient REPLICA IDENTITY FULL` + reset pipeline |
| Job chết: `UnknownTopicOrPartitionException` | Submit Flink khi topic chưa tồn tại | Chạy `make hdos-cdc-wait` **trước** `make hdos-cdc-flink` |
| Deploy lại connector nhưng topic không được tạo | Kafka Connect giữ offset cũ theo **tên** connector | Đổi `CDC_CONN` trong Makefile sang tên mới |
| Connector fail: `wal_level must be 'logical'` | Chưa restart Postgres sau `ALTER SYSTEM` | `sudo pg_ctlcluster 14 main restart` trên `.67` |
| Connector fail: `password authentication failed for user "cdc_user"` | Chưa chạy `cdc/hdos-cdc-setup.sql` | Chạy script bằng superuser trên HIS |
| `"tasks": []` ngay sau PUT config | Task chưa kịp đăng ký | Đợi vài giây, gọi lại `make hdos-cdc-status` |

### 9.5 Chỉ số duy nhất phải canh: `wal_lag`

```sql
SELECT slot_name, active,
       pg_size_pretty(pg_wal_lsn_diff(pg_current_wal_lsn(), restart_lsn)) AS wal_lag
FROM pg_replication_slots;
```

- **Bình thường:** vài chục → vài trăm kB, lên xuống.
- **Nguy hiểm:** tăng đều, **không bao giờ tụt** → slot kẹt, WAL phình trên DB bệnh viện.
  Xử lý ngay, đừng đợi chạm ngưỡng 10GB.

### 9.6 ⚠️ Tắt CDC phải làm ĐỦ 2 BƯỚC

```bash
make hdos-cdc-down       # bước 1 — xoá connector
```
```sql
-- bước 2 — trên HIS. KHÔNG ĐƯỢC QUÊN.
SELECT pg_drop_replication_slot('hdos_patient_slot');
```

Chỉ `docker compose down` mà bỏ bước 2 = **slot vẫn sống, WAL phình trên HIS production**.
