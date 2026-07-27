# Quy trình END-TO-END: từ lúc ingest dữ liệu vào tới lúc lên màn hình (mẫu M01)

Tài liệu **xương sống**: đi hết một vòng dữ liệu, từ khi bên thứ ba bắn payload
JSON sang, tới khi con số hiện trên card của front-end. Đọc xong file này là đủ
để **viết tiếp** — thêm cột, thêm bảng, thêm endpoint, hay nhân bản cả một module
mới theo khuôn M01.

Các tài liệu khác đi sâu từng chặng; file này nối chúng lại thành một mạch:

| Chặng | Tài liệu chi tiết |
|---|---|
| Bên gửi → raw → silver | [`hdos-serving/docs/HUONG-DAN-INGEST.md`](../../hdos-serving/docs/HUONG-DAN-INGEST.md) |
| Trường của từng bảng | [`hdos-serving/docs/BANG-DU-LIEU-INGEST.md`](../../hdos-serving/docs/BANG-DU-LIEU-INGEST.md) |
| Kiến trúc backend serving | [`hdos-serving/docs/HUONG-DAN-NGUOI.md`](../../hdos-serving/docs/HUONG-DAN-NGUOI.md) |
| Template code cho AI | [`hdos-serving/docs/HUONG-DAN-AI.md`](../../hdos-serving/docs/HUONG-DAN-AI.md) |
| Cookbook "muốn làm X thì viết sao" | [`hdos-serving/docs/CONG-THUC.md`](../../hdos-serving/docs/CONG-THUC.md) |
| Hợp đồng API cho front-end | [`api-frontend.md`](./api-frontend.md) |

---

## 0. Toàn cảnh — 9 chặng

```
[1] Bên thứ ba / tool mock
      │  POST /api/v1/ingest/<table>   (JSON, lô ≤ 50.000 dòng)
      ▼
[2] ingest/router.py — validate all-or-nothing (pydantic)
      │
      ├─[3a] ingest/storage.py  → RAW: s3://hdos-warehouse/hdos-raw/<table>/ingest_date=YYYY-MM-DD/*.json
      │                            (NDJSON, APPEND-ONLY — nguồn sự thật để replay/đối soát)
      │
      └─[3b] ingest/silver.py   → SILVER: <catalog Polaris>.hdos_silver.<table>
                                   (Iceberg/Parquet CÓ KIỂU, UPSERT theo PK)
                                              │
[4] Trino — query engine duy nhất             │  catalog: hdos_silver · polaris · polaris_silver
      ▼                                       ▼
[5] repository.py  ← nguồn khai ở app/core/sources.py (Source.table()/Source.ts())
      ▼   (chỉ SQL, trả list[dict])
[6] service.py     ← business logic: làm sạch input, dựng card/envelope, fallback mock
      ▼
[7] router.py      ← khai route + response_model  →  JSON qua HTTP
      ▼
[8] FRONT-END: api (Zod parse) → service (normalize) → hook (React Query) → component
      ▼
[9] Màn hình M01 "Điều hành Khám chữa bệnh"
```

Hai quy tắc bao trùm cả 9 chặng:

1. **Luồng một chiều.** Không có chặng nào gọi ngược lên chặng trước.
2. **Mỗi chặng chỉ làm một việc.** SQL chỉ ở repository; logic chỉ ở service;
   HTTP chỉ ở router; mapping tên trường chỉ ở FE service.

---

## 1. Chặng ingest — đưa dữ liệu vào

### 1.1 Gọi API

```bash
BASE=http://192.168.100.60:8000

curl -X POST "$BASE/api/v1/ingest/dim_phong_ban" \
     -H 'Content-Type: application/json' \
     -H 'X-API-Key: <key>' \
     -d '{"rows":[{"ma_phong_ban":"PB01","ten_phong_ban":"Khoa Nội"}],"source":"his"}'
```

Response:

```json
{ "status":"ok", "table":"dim_phong_ban", "rows":1, "batch_id":"a1b2c3d4",
  "path":"s3://hdos-warehouse/hdos-raw/dim_phong_ban/ingest_date=2026-07-27/...json",
  "silver":{"status":"ok","table":"hdos_silver.dim_phong_ban","rows":1} }
```

Ba cách bơm dữ liệu, cùng đi qua đúng endpoint này:

| Cách | Lệnh | Dùng khi |
|---|---|---|
| `curl` / HTTP client | xem trên | bên thứ ba tích hợp thật |
| File Excel (1 sheet = 1 bảng) | `tools/ingest_excel.py --file ../data/*.xlsx` | có sẵn file dữ liệu |
| Bộ seed cố định | `make seed-reset` (xem trước: `make seed-reset-dry`) | chưa có nguồn thật, cần test |

Bộ seed đọc từ `hdos-serving/seed/*.csv` — 33 bảng, dữ liệu CỐ ĐỊNH nên hai lần
chạy ra cùng kết quả. Muốn sinh lại bộ CSV thì dùng `tools/seed_build.py`.
⚠️ `make seed-reset` **XOÁ SẠCH** 33 bảng silver rồi nạp lại.

Các script sinh mock rời trước đây (`mockdata.py`, `seed_kcb_50.py`,
`seed_noitru.py`, `mockgen_m04.py`, …) đã bị **gỡ bỏ**: mỗi cái sinh một bộ dữ
liệu khác nhau nên chạy lẫn lộn là khoá ngoại không khớp giữa các module, và
không lần nào tái hiện lại được y hệt lần trước.

**Thứ tự bắt buộc: dim trước, fact sau** (fact tham chiếu khoá ngoại sang dim).

### 1.2 Cái gì xảy ra bên trong (`app/modules/ingest/router.py:69`)

1. `check_api_key` — chỉ chặn khi ENV `INGEST_API_KEY` được set.
2. `resolve_table` — bảng không có trong registry ⇒ **404**.
3. Validate từng dòng bằng pydantic model của bảng — **1 dòng sai là reject cả
   lô (422)**, để file raw không bao giờ lẫn bản ghi hỏng.
4. `storage.write_batch` — ghi raw. Lỗi ở đây ⇒ **502**, request coi như thất bại.
5. `silver.upsert_batch` — đẩy sang Iceberg. **Best-effort**: lỗi thì raw vẫn
   giữ, request vẫn 201, trạng thái nằm ở `silver.status`.

Vì sao tách raw/silver rạch ròi: raw là **append-only** để đối soát và dựng lại;
silver là bảng **có kiểu, upsert theo PK** để query. Silver hỏng lúc nào cũng
replay lại được từ raw; raw mất thì mất luôn.

### 1.3 Khử trùng lặp (điểm sống còn)

`silver.py` không append mù. Với mỗi lô:

1. dedup **trong lô** theo khoá tự nhiên (bản cuối thắng),
2. `tbl.overwrite(df, overwrite_filter=In(key, [các khoá trong lô]))` —
   xoá đúng các khoá đó rồi ghi bản mới, trong **một commit**.

⇒ Bắn lại cùng PK là **cập nhật**, không nhân đôi. Chạy lại cùng file Excel cũng
an toàn.

### 1.4 Muốn một bảng đi được tới silver: khai ĐÚNG 2 chỗ

| Chỗ | File | Nội dung |
|---|---|---|
| Hợp đồng nhận | `app/modules/ingest/schemas.py` | pydantic model + đăng ký vào `DIM_TABLES` / `FACT_TABLES` |
| Hợp đồng lưu | `app/modules/ingest/silver.py` → `TABLE_SPECS` | `key` (PK upsert) + `cols` (tên, kiểu pyarrow, converter) |

Thiếu `TABLE_SPECS` ⇒ raw vẫn vào, `silver.status = "skipped"`. Đây là triệu
chứng hay gặp nhất khi "ingest báo OK mà Trino không thấy bảng".

Bảng kiểu: `pa.string()/_str` · `pa.int32()|int64()/_int` · `pa.bool_()/_bool` ·
`pa.date32()/_date` · `pa.timestamp("us")/_ts` · `pa.float64()/_float`.

Sau khi sửa 2 file này phải **rebuild container** (`make hdos-up`) — code nằm
trong image.

---

## 2. Chặng lưu trữ — dữ liệu nằm ở đâu

```
MinIO (192.168.100.66:9001), bucket hdos-warehouse
├── hdos-raw/<table>/ingest_date=YYYY-MM-DD/<table>_<ts>_<batch>.json   ← NDJSON thô
└── hdos_silver/<table>/                                                ← Iceberg (Parquet + metadata)
```

Catalog (sổ đăng ký bảng) là **Polaris trên máy .66** — không còn service
stateful nào chạy local. Ingest ghi qua PyIceberg (`INGEST_CATALOG_*`), Trino đọc
qua catalog cùng tên. Hai bên dùng **biến môi trường riêng**, cố ý không tái dùng
chung, để đổi một bên không âm thầm hỏng bên kia.

Ba nguồn Trino mà serving đang đọc:

| Catalog.schema | Là gì | Cột `time_*` |
|---|---|---|
| `hdos_silver.hdos_silver` | silver từ **luồng ingest của ta** | timestamp thật |
| `polaris.hdos_dw` / `polaris.hdos_dm` | warehouse + mart **của partner** | mart: đã tổng hợp sẵn |
| `polaris_silver.hdos_dm` | mart SILVER của partner | **VARCHAR ISO** |

Khác biệt "timestamp thật vs VARCHAR ISO" là lý do tồn tại của `Source.ts()` ở
chặng sau — viết SQL sai chỗ này là `date(varchar)` lỗi cast.

Kiểm chứng bất cứ lúc nào:

```sql
-- make trino
SHOW TABLES FROM hdos_silver.hdos_silver;
SELECT count(*) FROM hdos_silver.hdos_silver.fact_kham_chua_benh;
SELECT * FROM hdos_silver.hdos_silver.fact_kham_chua_benh LIMIT 10;
```

---

## 3. Chặng serving — 4 lớp của backend

```
HTTP → router.py → service.py → repository.py → Database (Trino)
                                      ▲
                        app/core/sources.py (Source: schema + kiểu cột thời gian)
```

Bố cục module M01 (`app/modules/m01_kham_chua_benh/`):

```
router.py            # AGGREGATOR: gom 17 sub-router dưới prefix /api/v1/m01
dependencies.py      # get_database / get_sources / service_provider  (DI)
data.py              # mock fallback — "demo không bao giờ chết"
common/              # dùng chung: schemas · repository (fragment SQL) · status · pagination
features/<ten>/      # MỖI NGHIỆP VỤ 1 FOLDER: router · service · repository · schemas
```

### 3.1 Bất biến (vi phạm là sai kiến trúc, không phải "phong cách")

1. `router → service → repository → Database`, một chiều.
2. **SQL chỉ ở `repository.py`.**
3. **Business logic chỉ ở `service.py`** (dựng card, status, envelope phân trang,
   fallback mock, làm sạch input).
4. **Router mỏng**: chỉ `@router.get`, `Query(...)`, `response_model`, gọi đúng
   một method service.
5. Tên schema **không hard-code trong feature** — luôn qua `self.silver`,
   `self.silver_dm`, `self.polaris_silver`, `self.dm`.
6. Input người dùng phải qua `gold.safe_date/safe_str/safe_limit` **ở service**
   trước khi xuống repository. Không f-string thẳng vào SQL.
7. **Giữ nguyên tên trường JSON** mà FE đang đọc (đặt `AS` trong SQL hoặc map ở
   service).

### 3.2 Nguồn dữ liệu đổi được mà không sửa SQL

`app/core/sources.py`:

```python
Source("hdos_silver.hdos_silver", time_is_varchar=False)
  .table("fact_kham_chua_benh")   # → "hdos_silver.hdos_silver.fact_kham_chua_benh"
  .ts("f.time_dang_ky_kham")      # → cột nguyên (timestamp) HOẶC
                                  #   from_iso8601_timestamp(nullif(col,'')) nếu varchar
```

Viết SQL bằng `src.table()` + `src.ts()` thì **đổi nguồn = đổi đúng một dòng**
(`src = self.silver` → `src = self.polaris_silver`), hoặc đổi bằng ENV mà không
chạm code (`HDOS_SILVER_DM_SCHEMA`, `HDOS_SILVER_DM_TIME_VARCHAR`).

### 3.3 Wiring (DI)

`dependencies.py` có 3 thứ, dùng lại cho mọi feature:

```python
get_database()  -> TrinoDatabase()          # đổi engine / bơm bản giả khi test
get_sources()   -> default_kcb_sources()    # đọc ENV 1 lần (lru_cache)
service_provider(RepoCls, ServiceCls)       # dependency dựng ServiceCls(RepoCls(db, sources))
```

Nhờ `Database` là Protocol 2 method (`query`, `query_or`), test chỉ cần
`app.dependency_overrides[deps.get_database] = lambda: FakeDatabase([...])` —
repository/service/router không phải sửa.

### 3.4 Một feature trông như thế nào — `features/kpis/`

| File | Nội dung thật |
|---|---|
| `repository.py` | 4 câu SQL: `count_visits_today`, `wait_avg_today`, `count_emergency_today`, `max_wait_today` — mỗi câu `self._q(sql, fallback)` |
| `service.py` | ghép 4 kết quả thành 4 card `{label, value, trend, status, unit?}`, cuối hàm `return cards or data.KPIS` |
| `schemas.py` | `from ...common.schemas import KpiCard` (re-export, không định nghĩa lại) |
| `router.py` | `@router.get("/kpis", response_model=list[schemas.KpiCard], response_model_exclude_none=True)` |

`response_model_exclude_none=True` ở đây **không phải chi tiết vụn**: FE khai
`unit: z.string().optional()` — nhận `undefined`, **không nhận `null`**. Gửi
`unit: null` là vỡ Zod và sập cả trang. Đây là ví dụ điển hình cho việc hợp đồng
API ràng hai repo với nhau.

---

## 4. Chặng front-end — từ JSON tới pixel

Repo `front-end-cua-dang-db/hdos-v3`, module M01 nằm ở `src/features/clinical/`:

```
config/env.ts          VITE_API_BASE_URL (Zod validate lúc load — sai là fail fast)
   ▼
shared/api/http-client.ts   axios instance: baseURL, timeout, Bearer token, chuẩn hoá lỗi
   ▼
features/clinical/api/clinical.api.ts        transport + Zod parse WIRE schema
   ▼
features/clinical/services/clinical.service.ts  fan-out Promise.all + normalize sang view-model
   ▼
features/clinical/hooks/use-*.ts             React Query (key lấy từ clinical.query-keys.ts)
   ▼
features/clinical/pages|components/          render, không biết gì về HTTP
```

Vai trò từng lớp, đúng như backend:

- **api**: chỉ gọi HTTP + `schema.parse(data)`. Không map, không logic. Schema
  Zod là **nguồn sự thật duy nhất của shape trên dây**.
- **service**: chỗ duy nhất được đổi tên/định dạng
  (`toClinicalKpi`: `label→key/label`, `value.toLocaleString('vi-VN')`,
  `status→tone`). Màn overview gọi 5 endpoint song song bằng `Promise.all`.
- **hook**: chỉ điều phối cache/refetch (`useClinicalOverview` refetch 60s).
- **component**: nhận view-model, render.

---

## 5. Ví dụ xuyên suốt — bám một trường từ payload tới card

Lấy KPI **"Tổng số ca cấp cứu trong ngày"**:

| # | Nơi | Chuyện gì xảy ra |
|---|---|---|
| 1 | payload | bên gửi bắn `"is_ca_cap_cuu": true` trong `fact_kham_chua_benh` |
| 2 | `ingest/schemas.py:82` | `is_ca_cap_cuu: bool \| int` — bắt buộc, thiếu ⇒ 422 cả lô |
| 3 | `ingest/storage.py` | dòng NDJSON vào raw, kèm `_ingested_at`/`_batch_id`/`_source` |
| 4 | `ingest/silver.py:236` | `("is_ca_cap_cuu", pa.bool_(), _bool)` → cột boolean trong Iceberg |
| 5 | Trino | `SELECT count(*) … WHERE is_ca_cap_cuu = true AND date(time_dang_ky_kham)=current_date` |
| 6 | `features/kpis/repository.py` | `count_emergency_today()` chạy đúng câu đó, fallback `None` |
| 7 | `features/kpis/service.py` | dựng card `{label:"Tổng số ca cấp cứu trong ngày", value, trend:"hôm nay", status}` |
| 8 | `features/kpis/router.py` | `GET /api/v1/m01/kpis` trả mảng card |
| 9 | FE `clinical.api.ts` | `clinicalKpiResponseSchema` parse `{label,value,unit?,trend,status}` |
| 10 | FE `clinical.service.ts:68` | `toClinicalKpi` → view-model `{key,label,value,unit,tone,trend,trendLabel}` |
| 11 | FE `clinical-operations-page.tsx` | `<KpiGrid kpis={data.kpis}/>`; bấm vào tile mở drawer `emergency-visits` |

Muốn thêm KPI mới thì đi đúng 11 bước này — bỏ bước nào là chỗ đó đứt.

---

## 6. Công thức viết tiếp

### 6.1 Thêm một CỘT vào bảng đã có

1. `ingest/schemas.py`: thêm field — **để tuỳ chọn** (`| None = None`), nếu không
   mọi bên gửi chưa cập nhật sẽ 422 ngay lần bắn kế tiếp.
2. `ingest/silver.py` → `TABLE_SPECS`: thêm `(tên, kiểu pyarrow, converter)`.
3. Rebuild (`make hdos-up`). `_evolve_schema` tự `ALTER TABLE … ADD COLUMN` ở lần
   POST đầu tiên. Dòng cũ đọc ra `NULL` — Iceberg không viết lại file cũ.
4. Chỉ **thêm** cột là tự động. **Đổi kiểu / xoá cột** phải làm tay và cân nhắc,
   cả hai đều có thể làm hỏng query đang chạy.

> Dòng đã ingest **trước** khi có cột sẽ mang NULL vĩnh viễn — raw của chúng cũng
> không chứa trường đó nên replay cũng không dựng lại được.

### 6.2 Thêm một BẢNG mới

Đúng 2 file (§1.4) + rebuild. Endpoint `/api/v1/ingest/<bảng mới>` và mục trong
`GET /api/v1/ingest/tables` **tự có**, không phải khai route.

### 6.3 Thêm một ENDPOINT (nghiệp vụ) mới cho M01

Endpoint `GET /api/v1/m01/top-khoa` chẳng hạn. Tên suy diễn cơ học từ path:

- folder = `features/top_khoa/` (bỏ `/`, `-`→`_`)
- class = `TopKhoaRepository` / `TopKhoaService`
- hàm route = `top_khoa`

Năm bước:

1. `features/top_khoa/__init__.py` — rỗng.
2. `schemas.py` — Pydantic kế thừa `ApiModel`; model đã có ở `common/schemas.py`
   thì **re-export**, đừng copy.
3. `repository.py` — `class TopKhoaRepository(BaseKcbRepository)`, SQL viết bằng
   `src.table()` / `src.ts()`, trả qua `self._q(sql, [])`.
4. `service.py` — nhận repo qua `__init__`, làm sạch input bằng `gold.safe_*`,
   dựng shape cuối, fallback `data.*` nếu cần.
5. `router.py` — `get_service = service_provider(TopKhoaRepository, TopKhoaService)`
   rồi một route duy nhất.

**Bắt buộc**: đăng ký ở `m01_kham_chua_benh/router.py` (import + thêm vào tuple
`for _sub in (...)`). Quên bước này là route không xuất hiện — lỗi hay gặp nhất.
`app/main.py` **không** phải sửa.

Code mẫu đầy đủ: [`CONG-THUC.md` §4](../../hdos-serving/docs/CONG-THUC.md).

### 6.4 Thêm một NGUỒN mới

`sources.py`: thêm field vào `KcbSources` + set trong `default_kcb_sources()`
(cho override bằng ENV) → expose trong `BaseKcbRepository.__init__` → dùng
`self.<ten_nguon>` trong repository. Quên bước expose thì repository không thấy.

### 6.5 Thêm một MODULE mới theo khuôn M01

Chỉ M01 (và một phần M02) đã theo kiến trúc vertical slice; M03–M21 vẫn là mock
phẳng (`data.py` + `router.py`). Nâng một module lên khuôn M01:

1. Tạo `app/modules/mXX_<ten>/` với `router.py` (aggregator), `dependencies.py`
   (copy từ M01, đổi bộ sources), `data.py`, `common/`, `features/`.
2. Khai bộ nguồn riêng trong `core/sources.py` (`XxxSources` +
   `default_xxx_sources()`) — M02 là ví dụ đang có: nó đọc warehouse partner
   `hdos_dw`, khác M01 đọc luồng ingest.
3. Chuyển từng endpoint cũ thành một folder trong `features/`, mỗi lần một cái;
   endpoint chưa có dữ liệu thật thì để service trả thẳng `data.*` (mẫu:
   `features/forecast/` — không có `repository.py`).
4. `app/main.py` đã include sẵn router của mọi module — chỉ cần giữ tên biến
   `router` trong aggregator.

### 6.6 Thêm màn hình / widget bên front-end

1. `schemas/<feature>.schema.ts` — wire schema Zod đúng shape backend trả.
2. `api/<feature>.api.ts` — hàm fetch + `parse`.
3. `types/` — kiểu suy ra từ schema.
4. `services/<feature>.service.ts` — normalize sang view-model.
5. `hooks/<feature>.query-keys.ts` + `hooks/use-*.ts` — key và query.
6. `components/` + `pages/` — render.
7. Route trong `src/app/router.tsx` nếu là màn hình mới.

---

## 7. Kiểm chứng & gỡ lỗi theo từng chặng

Nguyên tắc: **đi từ dưới lên**. Đứt ở đâu thì triệu chứng ở đó.

| Triệu chứng | Chặng hỏng | Cách xác nhận / xử lý |
|---|---|---|
| POST trả **422** | validate | đọc `details` — dòng nào, field nào; kiểu sai thì ép kiểu trước khi gửi |
| POST trả **404** | bảng chưa khai | `GET /api/v1/ingest/tables`; thiếu ⇒ khai `schemas.py` |
| POST trả **502** | MinIO/credential | kiểm `MINIO_ENDPOINT`, `AWS_*`, bucket tồn tại chưa |
| 201 nhưng `silver.status = "skipped"` | thiếu `TABLE_SPECS` | khai trong `silver.py`, rebuild |
| 201 nhưng `silver.status = "error"` | catalog/schema | đọc `detail`; thiếu cột ⇒ response kèm sẵn câu `ALTER TABLE …` |
| Trino `SHOW TABLES` không thấy bảng | catalog | bảng mới chỉ hiện sau lần ingest thành công đầu tiên |
| Endpoint trả **số mock** | SQL/Trino/nguồn | `self._q` nuốt lỗi rồi rơi về fallback — chạy tay câu SQL đó trên `make trino`; kiểm `HDOS_SILVER_SCHEMA` |
| Endpoint **không tồn tại** (404) | quên đăng ký | thêm sub-router vào aggregator + rebuild |
| Endpoint đúng, **FE trắng trang** | lệch hợp đồng | mở console: Zod báo field nào; thường là `null` gửi vào field `optional` |
| FE gọi sai host | env | `VITE_API_BASE_URL` trong `.env` của `hdos-v3` |

Bộ lệnh kiểm tra nhanh trước khi commit backend:

```bash
cd kafka-flink/hdos-serving
python -m compileall -q app/core app/modules/m01_kham_chua_benh
python - <<'PY'
from fastapi import FastAPI
from app.modules.m01_kham_chua_benh import router as agg
app = FastAPI(); app.include_router(agg.router)
paths = sorted(p for p in app.openapi()["paths"] if "m01" in p)
print(len(paths), "routes"); print("\n".join(paths))
PY
```

PASS = compile sạch · endpoint mới có trong danh sách · mock fallback (nếu có)
validate được với `response_model`.

---

## 8. Chạy cả hệ thống

```bash
# BACKEND
cd kafka-flink
cp .env.example .env      # điền POLARIS_/INGEST_CATALOG_/AWS_ ...
make up                   # trino
make hdos-up              # API → http://localhost:8000/docs
make trino                # CLI soi dữ liệu
make hdos-logs            # log API

# đổ dữ liệu mẫu (XOÁ SẠCH 33 bảng rồi nạp lại từ seed/*.csv)
make seed-reset-dry       # xem trước sẽ làm gì
make seed-reset

# FRONT-END
cd front-end-cua-dang-db/hdos-v3
npm install && npm run dev      # http://localhost:3000
```

Sửa code backend xong **phải `make hdos-up`** (code nằm trong image). Muốn
auto-reload thì chạy `uvicorn app.main:app --reload --port 8000` trong `.venv`.

---

## 9. Biến môi trường quan trọng

**Ingest (ghi):**

| ENV | Mặc định | Ý nghĩa |
|---|---|---|
| `INGEST_API_KEY` | (trống) | Bật thì POST cần `X-API-Key`. **Production bắt buộc set** |
| `INGEST_MAX_ROWS` | `50000` | Trần số dòng mỗi lô |
| `INGEST_SILVER_ENABLED` | `1` | `0` = chỉ ghi raw |
| `INGEST_CATALOG_URI` / `_NAME` / `_CREDENTIAL` / `_SCOPE` | — | Catalog Polaris (.66) cho PyIceberg |
| `INGEST_SILVER_NAMESPACE` | `hdos_silver` | Namespace bảng silver |
| `MINIO_ENDPOINT` / `MINIO_BUCKET_HDOS` / `HDOS_RAW_PREFIX` | `…66:9001` / `hdos-warehouse` / `hdos-raw` | Raw zone |
| `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` | — | Khoá S3 của MinIO |

**Serving (đọc):**

| ENV | Mặc định | Ý nghĩa |
|---|---|---|
| `TRINO_HOST` / `TRINO_PORT` / `TRINO_USER` | `trino` / `8080` / `hdos` | Kết nối Trino |
| `TRINO_TIMEZONE` | `Asia/Ho_Chi_Minh` | **Bắt buộc** — cột `time_*` silver là giờ VN |
| `HDOS_SILVER_SCHEMA` | `hdos_silver.hdos_silver` | Nguồn silver của M01/M02 |
| `HDOS_SILVER_DM_SCHEMA` / `_TIME_VARCHAR` | = silver / `0` | Nguồn các drawer phân trang |
| `HDOS_POLARIS_SILVER_SCHEMA` | `polaris_silver.hdos_dm` | Nguồn `/clinic-rooms` |
| `HDOS_GOLD_SCHEMA` / `HDOS_DM_SCHEMA` | `hdos_dw` / `hdos_dm` | Warehouse + mart partner |

**Front-end:** `VITE_API_BASE_URL` (trỏ tới hdos-serving) · `VITE_API_TIMEOUT`.

---

## 10. Những chỗ hay sai (tổng hợp)

1. Khai bảng ở `schemas.py` mà quên `TABLE_SPECS` → chỉ có raw, không có silver.
2. Bắn fact trước dim → FK treo, join ra rỗng.
3. Cột thời gian gửi không phải ISO-8601 → silver nhận NULL, mọi KPI tính bằng
   hiệu hai mốc đều sai.
4. Viết SQL trong service/router → sai kiến trúc, không đổi nguồn được nữa.
5. Đọc nguồn VARCHAR mà quên `src.ts()` → `date(varchar)` lỗi cast → endpoint
   âm thầm rơi về mock.
6. f-string input người dùng thẳng vào SQL → thiếu `gold.safe_*`.
7. Quên đăng ký sub-router ở aggregator → endpoint không tồn tại.
8. `response_model` quá chặt → mock fallback ném 500; hoặc gửi `null` vào field
   FE khai `optional` → Zod vỡ, trắng trang.
9. Sửa code xong quên rebuild container → tưởng code không ăn.
10. Định nghĩa lại model đã có ở `common/schemas.py` thay vì re-export → hai
    contract lệch nhau theo thời gian.
