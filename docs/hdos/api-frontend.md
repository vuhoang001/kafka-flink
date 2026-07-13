# HDOS Serving API — tài liệu cho Frontend

Base URL: `http://192.168.100.60:8000`
Swagger (tự sinh, luôn đúng nhất): `http://192.168.100.60:8000/docs`

CORS đang mở `*` nên gọi thẳng từ browser được, không cần proxy.

---

## ⚠️ ĐỌC TRƯỚC — 3 điều quyết định cách hiển thị

### 1. Không phải endpoint nào cũng là dữ liệu thật

Backend đang chạy **hỗn hợp**: một số field lấy từ warehouse (số thật của bệnh viện),
số còn lại vẫn là **mock** vì HIS không có nguồn. Cột "Nguồn" trong bảng dưới ghi rõ.

Đừng gắn nhãn "realtime" hay "hôm nay" lên mấy field mock.

### 2. Dữ liệu HIS dừng ở ~11/06/2026

Số thật là **số của ngày cuối cùng có dữ liệu**, không phải hôm nay. Backend đã gắn
mốc ngày vào `trend` (ví dụ `"census 03/06"`, `"ngày 11/06"`) — **hãy hiển thị mốc đó**,
đừng ghi đè bằng "hôm nay".

Hệ quả trực quan: card "Lượt khám hôm nay" trả `value: 3` — đó là số thật của
11/06/2026 (ngày cuối, dữ liệu ít), không phải lỗi API.

### 3. API không bao giờ ném lỗi vì warehouse chết

Nếu Trino tắt, endpoint **rơi về mock** thay vì trả 500. Nên FE không cần xử lý lỗi
đặc biệt — nhưng cũng có nghĩa **200 OK không đảm bảo là số thật**.

---

## Executive Dashboard — `/api/v1/dashboard`

### `GET /kpis` → 7 card

Trả mảng, shape đồng nhất, render thẳng thành tile:

```json
[
  {"label":"Lượt khám hôm nay","value":3,"trend":"▼ 99% so hôm trước · ngày 11/06","status":"info"},
  {"label":"Doanh thu","value":0.0,"unit":"tỷ","trend":"ngày 12/06","status":"warning"},
  {"label":"BN nội trú","value":546,"trend":"13 khoa nội trú · census 03/06","status":"info"},
  {"label":"BOR toàn viện","value":71,"unit":"%","trend":"cao nhất Khoa Nội nhi tổng hợp 100%","status":"warning"},
  {"label":"Cảnh báo active","value":7,"trend":"2 L3 cần xử lý","status":"critical"},
  {"label":"Xe 115 hoạt động","value":6,"trend":"3 đang active","status":"success"},
  {"label":"Tổng bệnh nhân","value":16143,"trend":"CDC realtime từ HIS","status":"success"}
]
```

| Card | Nguồn |
|---|---|
| Lượt khám hôm nay | **THẬT** — `mart_patient_flow_daily` |
| Doanh thu | **THẬT** — `mart_revenue_daily` |
| BN nội trú | **THẬT** — census giường |
| BOR toàn viện | **THẬT** — census / số giường |
| Cảnh báo active | mock |
| Xe 115 hoạt động | mock |
| Tổng bệnh nhân | **THẬT — CDC realtime**, cập nhật ~15s sau khi HIS đổi |

`status` ∈ `info | success | warning | critical` → map sang màu.
`unit` có thể **không tồn tại** → phải xử lý `undefined`.
Số card **có thể là 6** nếu warehouse chưa dựng bảng CDC → đừng hardcode 7.

### `GET /bed-occupancy` → 13 khoa · **CÓ FILTER**

```json
[{"name":"Khoa Nội nhi tổng hợp","beds":125,"occupied":126,"type":"peds","bor_pct":100}]
```

| Filter | Kiểu | Ý nghĩa |
|---|---|---|
| `dept` | string | Khớp **một phần**, không phân biệt hoa thường. `?dept=nhi` |
| `type` | enum | `critical` `ob` `peds` `surg` `med` |
| `min_bor` | int 0-100 | Chỉ khoa BOR ≥ N. `?min_bor=80` để làm bảng "khoa quá tải" |

**Nguồn: THẬT.** `beds` = số giường kế hoạch, `occupied` = số bệnh nhân census.

⚠️ `occupied` **có thể lớn hơn** `beds` (khoa kê giường tạm) — ví dụ `126/125`.
`bor_pct` đã được **kẹp trần 100%**, nhưng nếu bạn tự tính lại từ `occupied/beds`
thì nhớ kẹp, nếu không sẽ ra 101% trông như bug.

### Các endpoint còn lại (đều **mock**, không filter)

`GET /alerts` · `GET /patient-flow` · `GET /ems` · `GET /pathways` · `GET /population-health`

`GET /revenue` — **nửa thật**: `breakdown[].actual_pct` là số thật, `plan_pct` là kế hoạch mock.

---

## M01 · Khám chữa bệnh — `/api/v1/m01`

### `GET /kpis` → 4 card

| Card | Nguồn |
|---|---|
| Tổng lượt khám | **THẬT** |
| Chờ khám TB · Chờ max · Triage P1/P2/P3 | **mock** — HIS không có mốc thời gian hàng đợi (giờ đăng ký / giờ được gọi), nên không tính được |

### `GET /flow-daily` → chuỗi thời gian · **CÓ FILTER** — dùng vẽ line chart

```json
[{"date_key":"2026-06-01","year":2026,"month":6,"so_luot_kham":483,"so_benh_nhan":477}]
```

| Filter | Kiểu | Mặc định |
|---|---|---|
| `from` | `YYYY-MM-DD` | — |
| `to` | `YYYY-MM-DD` | — |
| `limit` | int 1-500 | 30 |
| `order` | `asc` \| `desc` | `desc` |

**Vẽ chart thì dùng `order=asc`**, không thì đường đi ngược.
Sai định dạng ngày → **400** kèm message rõ ràng (đây là lỗi 4xx duy nhất của API).

```
GET /api/v1/m01/flow-daily?from=2026-05-01&to=2026-06-11&order=asc&limit=60
```

Dữ liệu có **149 ngày**, tới ~11/06/2026.

### `GET /visits-by-department` → 19 khoa · **CÓ FILTER**

```json
[{"departmentname":"Khoa khám bệnh","so_chi_dinh":813239,"doanh_thu":19926159073.0,"phan_bhyt":3684026665.0}]
```

| Filter | Kiểu | Mặc định |
|---|---|---|
| `dept` | string (khớp một phần) | — |
| `limit` | int 1-500 | 50 |

**Nguồn: THẬT.** `doanh_thu` / `phan_bhyt` đơn vị **VNĐ** (số rất lớn — nhớ format, chia 1e9 ra tỷ).

### Mock, không filter

`GET /clinic-rooms` · `GET /forecast` · `GET /patient-flow`
`GET /emergency-cases?triage=P1|P2|P3` — mock nhưng **có filter** (lọc trên mock).

---

## M02 · Giường & Nội trú — `/api/v1/m02`

### `GET /kpis` → 4 card

| Card | Nguồn |
|---|---|
| BOR toàn viện | **THẬT** — 71% |
| Giường đang dùng | **THẬT** — `"546/769"` (chuỗi, không phải số!) |
| Sepsis Alert NEWS2≥5 | mock — HIS không có điểm NEWS2 |
| **LOS trung bình** | **THẬT** — 3.6 ngày |

⚠️ Card thứ 4 **đã đổi**: trước là "Dự báo xuất viện" (AI mock, không có nguồn),
nay là **"LOS trung bình"** (`value: 3.6`, `unit: "ngày"`). Nếu FE đang hardcode
label thì phải sửa.

⚠️ `Giường đang dùng` có `value` là **string** `"546/769"`, không phải number.

### `GET /departments` → 13 khoa · **CÓ FILTER**

```json
[{"name":"Khoa Sản đẻ","beds":115,"occupied":71,"type":"ob","bor_pct":62,
  "bed_map":[{"bed_no":1,"state":"occupied"},{"bed_no":2,"state":"free"}]}]
```

| Filter | Kiểu | Ghi chú |
|---|---|---|
| `name` | string | Khớp **một phần**. `?name=Sản` → 4 khoa |

**Nguồn: `beds`/`occupied`/`bor_pct` là THẬT.**

⚠️ **`bed_map` KHÔNG phải sơ đồ giường thật.** Nó chỉ dựng lại: `occupied` giường đầu
đánh dấu `occupied`, phần còn lại `free`. HIS có `bedid` nhưng gold chưa map số hiệu
giường → **không biết giường số mấy đang có người**.
→ Dùng để vẽ heatmap tỉ lệ. **Đừng dùng để tìm giường trống cụ thể** cho bệnh nhân.

`bed_map` dài bằng `beds` (tới 125 phần tử/khoa) → response khá nặng, cân nhắc chỉ
gọi khi user mở chi tiết khoa.

### `GET /los-by-department` · **CÓ FILTER**

```json
[{"departmentname":"Khoa Nội nhi tổng hợp","so_dot_dieu_tri":1880,"los_trung_binh":6.5}]
```

| Filter | Kiểu | Mặc định | Ghi chú |
|---|---|---|---|
| `inpatient_only` | bool | **`true`** | **Nên để nguyên** |
| `dept` | string | — | Khớp một phần |
| `min_cases` | int | 0 | Bỏ khoa < N đợt |

⚠️ **Đừng đặt `inpatient_only=false`** trừ khi hiểu rõ hậu quả: khoa ngoại trú
("Khoa khám bệnh" — 40,459 đợt, LOS **0 ngày**) sẽ lọt vào và kéo mọi biểu đồ về 0.
Mặc định `true` = chỉ 13 khoa nội trú thật.

### Mock

`GET /inpatients?dept=&status=` · `GET /inpatients/{mrn}` — danh sách BN nội trú vẫn mock
(có tên người, NEWS2, ICD — đều là dữ liệu giả).

---

## Tóm tắt filter (để FE map nhanh)

| Endpoint | Filter | Nguồn |
|---|---|---|
| `dashboard/bed-occupancy` | `dept` `type` `min_bor` | THẬT |
| `m01/flow-daily` | `from` `to` `limit` `order` | THẬT |
| `m01/visits-by-department` | `dept` `limit` | THẬT |
| `m01/emergency-cases` | `triage` | mock |
| `m02/departments` | `name` | THẬT |
| `m02/los-by-department` | `dept` `inpatient_only` `min_cases` | THẬT |
| `m02/inpatients` | `dept` `status` | mock |

**Quy ước chung:** mọi filter tên khoa (`dept` / `name`) đều là **khớp một phần,
không phân biệt hoa thường**. Tên khoa thật rất dài ("Khoa hỗ trợ sinh sản - nam học"),
nên FE nên cho user chọn từ dropdown lấy từ `dashboard/bed-occupancy` thay vì gõ tay.

---

## Những gì KHÔNG thể lên số thật (đừng chờ)

| Thứ | Vì sao |
|---|---|
| Thời gian chờ khám, chờ max | HIS không lưu mốc giờ đăng ký / giờ được gọi vào |
| Triage P1/P2/P3 | Không có trường phân loại cấp cứu |
| Sepsis NEWS2 | HIS không tính điểm NEWS2 |
| Dự báo AI (lượt khám, xuất viện) | Chưa có model |
| Xe 115, Clinical Pathway, Population Health | Ngoài phạm vi dữ liệu HIS hiện có |
| Sơ đồ giường cụ thể | Gold chưa map số hiệu giường (xem `bed_map`) |
