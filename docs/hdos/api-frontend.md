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
  {"label":"Doanh thu","value":66.02,"unit":"tỷ","trend":"kỳ dữ liệu 17/01–12/06","status":"info"},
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

⚠️ **`unit` của card Doanh thu KHÔNG cố định là "tỷ" nữa (30/07/2026)** — nó là
`"đ"` / `"triệu"` / `"tỷ"` tuỳ độ lớn. Lý do: khi tile đọc doanh thu MỘT NGÀY từ
luồng ingest (bệnh viện 50 giường, cỡ mươi triệu), ép về tỷ cho ra `0.01` và
người xem đọc thành "hệ thống không chạy". Cùng quy tắc với card của M06, nên hai
màn không còn hiện cùng một số theo hai kiểu. **Đọc `unit` từ payload, đừng ghim
chữ "tỷ" ở FE.**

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

## M06 · Tài chính — `/api/v1/m06`  ⚠️ HỢP ĐỒNG ĐÃ ĐỔI (30/07/2026)

**FE PHẢI SỬA MÀN TÀI CHÍNH.** Module dựng lại toàn bộ trên silver luồng ingest,
bỏ sạch mock và bỏ hẳn mart doanh thu của partner. **Năm endpoint cũ nay 404:**

| Endpoint cũ | Thay bằng | Vì sao bỏ |
|---|---|---|
| `/revenue/daily` | `/revenue/hourly` (biểu đồ của tab là theo GIỜ) | không có trong spec màn M06 |
| `/insurance-summary` | `/revenue/breakdown` | nội dung trùng, nay tính trên dữ liệu của ta |
| `/rcm` (pipeline 10 bước) | `/rcm/kpis` (3 card) | 10 bước TOÀN BỘ là mock — HIS không ghi mốc eligibility / pre-auth / coding |
| `/drg` | *(không có)* | spec đánh **Display = No** cho cả 4 widget DRG, ghi "Đề xuất để lại" |
| `/profitability` | `/revenue/detail?ma_phong_ban=` cho phần doanh thu | spec **Display = No** — cần chi phí gián tiếp từ phần mềm kế toán NGOÀI HIS |

Tám endpoint mới, **8/8 là số THẬT**:

| Endpoint | Widget |
|---|---|
| `GET /kpis` | 4 card tab Doanh thu realtime |
| `GET /kpis/detail?card=&…` | **drawer của MỌI card KPI** — một cửa cho cả 4 |
| `GET /revenue/hourly` | biểu đồ doanh thu theo giờ |
| `GET /revenue/breakdown?ky=ngay\|thang` | biểu đồ tròn cơ cấu theo đối tượng |
| `GET /revenue/detail?ky=&doi_tuong_key=&ma_phong_ban=&loai_phieu=&chi_doanh_thu=&limit=&offset=` | modal danh sách khi bấm card doanh thu |
| `GET /billing-alerts?ngay=&ma_phong_ban=&limit=&offset=` | bảng Cảnh báo sai lệch chỉ định/thanh toán |
| `GET /rcm/kpis` | 3 card tab Revenue Cycle |
| `GET /insurance-claims?thang=&trang_thai=&ma_phong_ban=&limit=&offset=` | bảng Hồ sơ BHYT đang xử lý |

### Bốn chỗ FE dễ vỡ

1. **`unit` của card doanh thu THAY ĐỔI theo giá trị** — `"đ"` / `"triệu"` / `"tỷ"`.
   Bệnh viện trong bộ dữ liệu có 50 giường, doanh thu ngày cỡ mươi triệu; ép về
   "tỷ" thì mọi card hiện `0.01`. **Đừng hard-code đơn vị**, đọc từ `unit`. Card có
   thêm `so_tien` là số VNĐ thô nếu FE muốn tự định dạng.

   ⚠️ **Tile "Doanh thu" của Executive Dashboard cũng đổi theo (30/07/2026)** —
   trước đây nó luôn `unit: "tỷ"` nên FE có thể đã ghim cứng chữ "tỷ" ở đó. Giờ
   nó dùng chung quy tắc này: đọc `unit` từ payload. Cùng một con số 14.316.200đ
   thì cả hai màn đều hiện "14,3 triệu", không còn màn này 14,3 màn kia 0,01.
2. **Mỗi card mang MỐC RIÊNG trong `trend`, không có nhãn chung cho cả trang.** Thu
   ngân chạy realtime, RPA quét theo mẻ, BHXH trả lời theo tuần — ba mốc không bao
   giờ trùng. Gộp thành một dòng "hôm nay" ở đầu trang là hứa một điều không đúng.
3. **`/revenue/detail` trả DÒNG DỊCH VỤ, không phải phiếu.** `total` = số dòng,
   `tong_hop.so_phieu` = số phiếu (DISTINCT). Hai con số khác nhau có chủ ý; nhiều
   dòng chung một `so_phieu` là hình dạng đúng của phiếu thu.
4. **Card "Sai lệch RPA" và bảng `/billing-alerts` neo CÙNG một ngày** — bấm card là
   mở bảng với đúng bộ lọc đó, nên `card.value` = `page.tong_rui_ro`. Nếu FE tự
   truyền `ngay` khác thì hai số sẽ lệch, và đó là do FE chứ không phải backend.

### Drill-down: bấm card nào cũng gọi `/kpis/detail`

Mỗi card trong `/kpis` mang sẵn trường **`card`** — truyền thẳng nó vào
`/kpis/detail?card=…`. **Đừng map theo vị trí mảng**: đổi thứ tự card một lần là
drawer mở nhầm bảng, còn `card` thì không.

| `card` | Trả về | Hạt |
|---|---|---|
| `doanh_thu_ngay` | `phieu_thu[]` của ngày báo cáo | dòng dịch vụ trên phiếu |
| `doanh_thu_thang` | `phieu_thu[]` lũy kế tháng | dòng dịch vụ trên phiếu |
| `sai_lech_rpa` | `ho_so[]` RPA rà ra lỗi | hồ sơ BHYT |
| `doi_soat_bhyt` | `ho_so[]` đã có kết quả từ BHXH | hồ sơ BHYT |

**HAI MẢNG, MỖI LẦN CHỈ MỘT CÁI CÓ DỮ LIỆU** (`phieu_thu` hoặc `ho_so`) — hai card
doanh thu đứng trên hạt *dòng phiếu thu*, hai card BHYT đứng trên hạt *hồ sơ*. Đọc
mảng nào thì theo bảng trên, đừng nối hai mảng lại.

**⚠️ `gia_tri_card` ≠ `tong_hop`, và đó là chủ ý:**

- `gia_tri_card` — **luôn bằng con số hiện trên card**, không đổi khi lọc trong
  drawer. Dùng nó cho tiêu đề drawer ("Doanh thu hôm nay: 14,3 triệu").
- `tong_hop` — cộng trên tập **đang xem** (đã áp bộ lọc phụ). Dùng cho dải tổng
  hợp dưới bảng.

Ví dụ: card RPA 7.827.000đ; lọc `ma_phong_ban=PB006` thì `tong_hop.tong_rui_ro`
còn 3.922.000đ nhưng `gia_tri_card` vẫn 7.827.000đ. Hiện cả hai để người dùng biết
mình đang xem một phần của bao nhiêu.

`don_vi_card` = `"đ"` hay `"%"` — ba card đầu là tiền, card đối soát là tỷ lệ.
Đừng ghi "7.827.000 %".

`card` sai ⇒ **400**, không trả card mặc định.

Bốn endpoint gốc (`/revenue/detail`, `/billing-alerts`…) **vẫn sống** và vẫn gọi
trực tiếp được — `/kpis/detail` uỷ quyền cho chính chúng, nên số không thể lệch.

### Chi tiết vài trường hay bị hiểu nhầm

- `/kpis` card 3 kèm `theo_khoa[]` — bấm vào một khoa thì gọi
  `/kpis/detail?card=sai_lech_rpa&ma_phong_ban=…` (hoặc `/billing-alerts` trực tiếp).
- `/rcm/kpis`: **ba card có hai CHIỀU TỐT ngược nhau** (clean claim càng cao càng
  tốt; denial + A/R càng thấp càng tốt), nên phần so sánh tháng trước nói bằng CHỮ
  ("tốt hơn 4.3%" / "xấu đi 3.1 ngày"), **không dùng mũi tên ▲▼**. Đừng render lại
  thành mũi tên — đọc lướt một hàng ba card sẽ hiểu ngược một nửa.
- `/insurance-claims`: `hanh_dong` đã áp sẵn quy tắc ba nhánh của spec
  (`Nộp` xanh · `Sửa` vàng · `Re-submit` đỏ · `Chờ BHXH` xám) từ tổ hợp
  `trang_thai` + `kq_ra_soat`, kèm `muc_do` để tô màu. **Đừng tự suy lại** — hai bên
  suy riêng là hai bên trôi khác nhau.
- `so_tien_rui_ro` **nullable**: hồ sơ sạch để `null`, không phải `0`. 0 đồng rủi ro
  là một khẳng định đã thẩm định; `null` là "không áp dụng".
- `ngay_cho` **nullable**: hồ sơ CHƯA GỬI thì chưa có gì để chờ. Hiện "—", đừng hiện 0.

---

## M07 · Chuỗi cung ứng — `/api/v1/m07`

Màn hình này **trộn hai mức độ tin cậy**, FE phải phân biệt được:

| Nhóm | Endpoint | Nguồn |
|---|---|---|
| Tồn kho | `/kpis` · `/inventory` · `/inventory/{ma_thuoc_vtyt}` | **THẬT** — silver luồng ingest |
| Mart partner | `/pharmacy-revenue` | THẬT · `/inventory-real` và `/consumption` bảng nguồn đang RỖNG |
| Chưa có nguồn | `/purchase-orders` · `/vendors` · `/cold-chain` · `/tenders` | **DỮ LIỆU MẪU** — mỗi dòng có `_mock: true` |

### `GET /kpis` — 4 card

Shape y hệt dashboard (`{label, value, unit?, trend, status}`). `unit` chỉ có ở
card thứ 4 (`"lô"`) — ba card kia đếm **mã**, card này đếm **lô**, đừng so với nhau.

`status` CÓ MÀU ở đây (khác m03/m04 để `info` hết): ba card cảnh báo đếm số mã đã
vượt ranh giới do chính bệnh viện đặt (`sl_ton_min`) hoặc đã về 0 — mô tả sự việc,
không phải chấm điểm. Về `info` khi giá trị = 0.

### `GET /inventory?status=&q=&limit=` — ENVELOPE, không phải mảng

```jsonc
{ "items": [...], "total": 100,
  "dem": { "tat_ca": 100, "het_kho": 6, "sap_het": 9, "du": 85 },
  "trang_thai": null, "ngay_chot": 20260728, "ngay_label": "kho chốt 28/07" }
```

- `dem` = số của 4 chip, đếm trên **TOÀN danh mục** — KHÔNG đổi khi đang lọc, để
  người dùng luôn thấy đường quay lại. **Bất biến: `het_kho + sap_het + du = tat_ca`.**
- `status` = `OUT` | `LOW` | `OK`. Giá trị lạ ⇒ bỏ qua bộ lọc, **không 400** (chip
  là thứ người dùng bấm; một link cũ dán lại không được làm trắng trang).
- `q` tìm theo mã, tên thương mại **và** hoạt chất.

Mỗi item: `{ma_thuoc_vtyt, name, abc_ved, ma_nhom_abc?, ma_nhom_ven?, current, min?,
don_vi_tinh?, expiry?, so_ngay_con_han?, so_lo_con_ton, status}`.

**Ba chỗ FE dễ vỡ:**

1. `current` / `min` là **số thực**, không phải int (đơn vị chia lẻ 0,5 chai là có
   thật). Khai `z.number().int()` là vỡ parse ở mặt hàng lẻ đầu tiên.
2. `expiry` **nullable** — mặt hàng không còn lô nào có tồn thì không có hạn FEFO
   để hiện. Đó chính là các mã "Hết kho", tức những dòng quan trọng nhất bảng.
3. `min` = `null` nghĩa là **chưa đặt định mức**, khác hẳn `0` ("không cần giữ
   tồn"). Hiện "—", đừng hiện 0.

`abc_ved` là chuỗi ghép `"A-V"` / `"B-E"` / `"–-N"` — dấu `–` = chưa phân loại.

### `GET /inventory/{ma_thuoc_vtyt}` — drawer Chi tiết

Trả `{mat_hang, lo[], + thuộc tính danh mục + 4 cột đấu thầu + mô tả nhóm ABC/VEN}`.
`lo[]` sắp theo **hạn tăng dần = thứ tự xuất kho (FEFO)**; lô đã hết vẫn trả về
nhưng xuống cuối.

`so_ngay_con_han` **ÂM = đã quá hạn**. Đừng kẹp về 0 ở bất kỳ tầng nào: quá hạn 12
ngày (phải huỷ) và còn hạn 12 ngày (phải xuất gấp) là hai việc ngược nhau.

Mã HTTP: **404** = không có mã đó trong danh mục · **503** = chưa đọc được kho dữ
liệu. Hai thứ khác nhau, đừng gộp — gộp thì lúc kho dữ liệu hỏng thật, màn hình
lại báo "không có mặt hàng này" và người đi sửa tìm nhầm chỗ.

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
| `m06/revenue/breakdown` | `ky` | THẬT |
| `m06/revenue/detail` | `ky` `doi_tuong_key` `ma_phong_ban` `loai_phieu` `chi_doanh_thu` `limit` `offset` | THẬT |
| `m06/billing-alerts` | `ngay` `ma_phong_ban` `limit` `offset` | THẬT |
| `m06/insurance-claims` | `thang` `trang_thai` `ma_phong_ban` `limit` `offset` | THẬT |
| `m07/inventory` | `status` `q` `limit` | THẬT |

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
| DRG Costing (M06) | Chưa chốt DRG grouper; HIS đã khảo sát không có màn DRG nào — spec đánh Display = No |
| Profitability theo khoa (M06) | Chi phí gián tiếp nằm ở phần mềm kế toán NGOÀI HIS — spec đánh Display = No |
| AI Forecast EOD (M06) | Dự báo ML trên chuỗi thời gian, spec xếp ngoài phạm vi |
