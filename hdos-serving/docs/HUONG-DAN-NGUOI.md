# HDOS Serving API — Hướng dẫn cho người

Tài liệu này dành cho **lập trình viên**: hiểu kiến trúc, chạy service, thêm một
nghiệp vụ mới từ đầu tới cuối, và đổi nguồn dữ liệu. Muốn để **AI** tự sinh nghiệp
vụ theo đúng khuôn, xem [`HUONG-DAN-AI.md`](./HUONG-DAN-AI.md).

---

## 1. Đây là gì

`hdos-serving` là **FastAPI** phục vụ dữ liệu tầng gold/silver cho front-end HDOS.
Nó đọc dữ liệu qua **Trino** (Iceberg/MinIO + mart Polaris) và trả JSON.

- Ngôn ngữ: Python 3.12 · FastAPI · uvicorn · trino-python-client.
- Không có DB nội bộ — mọi số liệu tính bằng SQL trên Trino.
- Triết lý "demo không chết": Trino lỗi/bảng trống → trả **mock** (`data.py`) thay vì 500.

## 2. Kiến trúc phân lớp (đã áp cho module m01)

Luồng 1 chiều, mỗi lớp một việc:

```
HTTP request
   │
   ▼
router.py      → chỉ khai báo route + tham số + response_model, gọi service
   │  (Depends)
   ▼
service.py     → business logic: làm sạch input, dựng KPI/card, envelope phân trang,
   │             fallback mock. KHÔNG viết SQL.
   ▼
repository.py  → TOÀN BỘ SQL. Trả dữ liệu thô (list[dict]/tuple). KHÔNG business logic.
   │
   ▼
Database       → nguồn thực thi (Trino). Interface ở app/core/database.py.
```

Nguồn dữ liệu (schema nào, cột thời gian kiểu gì) khai báo tập trung ở
`app/core/sources.py` và **inject** vào repository → đổi nguồn không phải sửa SQL.

### Bố cục thư mục (module m01 làm mẫu)

```
app/core/
├── database.py              # Database (Protocol) + TrinoDatabase
└── sources.py               # Source / KcbSources — đổi nguồn qua ENV

app/modules/m01_kham_chua_benh/
├── router.py                # AGGREGATOR: gom 14 sub-router
├── dependencies.py          # get_database / get_sources / service_provider (DI)
├── data.py                  # mock fallback
├── common/                  # phần DÙNG CHUNG giữa các nghiệp vụ
│   ├── schemas.py           # model chia sẻ (KpiCard, VisitByDepartment, ExamVisitRow…)
│   ├── repository.py        # BaseKcbRepository — fragment SQL lặp lại
│   ├── status.py            # ngưỡng + status()
│   └── pagination.py        # envelope()
└── features/                # MỖI NGHIỆP VỤ 1 FOLDER (vertical slice)
    ├── kpis/                # router.py, service.py, repository.py, schemas.py
    ├── clinic_rooms/
    ├── emergency_visits/
    ├── waiting_patients/
    ├── max_waiting_by_day/
    ├── forecast/            # thuần mock → không có repository.py
    └── …                    # (14 nghiệp vụ)
```

**Quy tắc bất biến:** router chỉ biết service · service chỉ biết repository ·
repository là nơi DUY NHẤT có SQL · nguồn dữ liệu chỉ đến từ `core/sources.py`.

## 3. Chạy service

### Cách 1 — Docker (khuyến nghị, giống production)

```bash
cd kafka-flink
make hdos-up            # = docker compose up -d --build hdos-serving
# Docs (Swagger UI): http://localhost:8000/docs
```

> Code nằm trong image → **sửa code xong phải rebuild** (`make hdos-up`) mới ăn.

### Cách 2 — Local (dev nhanh, auto-reload)

```bash
cd kafka-flink/hdos-serving
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Cần Trino chạy được ở `TRINO_HOST:TRINO_PORT`. Không có Trino thì API vẫn lên,
các endpoint rơi về mock.

### Đổ dữ liệu mẫu để test

Xem hướng dẫn đầy đủ trong docstring `tools/simulator.py`. Tóm tắt:

```bash
# Dữ liệu nhiều ngày (đủ quy trình + ca cấp cứu):
.venv/bin/python tools/mockdata.py --base-url http://localhost:8000 \
    --tables all --days 30 --visits-per-day 1200 --patients 1000

# Giả "đang chạy" realtime cho hôm nay:
.venv/bin/python tools/simulator.py            # Ctrl+C để dừng
.venv/bin/python tools/simulator.py --cleanup  # dọn dữ liệu SIM
```

## 4. Đổi nguồn dữ liệu

Có 2 cách, **không phải sửa SQL**:

### a) Qua biến môi trường (nhanh nhất)

| ENV | Mặc định | Ý nghĩa |
|---|---|---|
| `TRINO_HOST` / `TRINO_PORT` / `TRINO_USER` | `trino` / `8080` / `hdos` | Kết nối Trino |
| `TRINO_CATALOG` | `polaris` | Catalog mặc định |
| `TRINO_TIMEZONE` | `Asia/Ho_Chi_Minh` | **Bắt buộc** — cột time_* silver là giờ VN |
| `HDOS_GOLD_SCHEMA` | `hdos_dw` | Namespace gold |
| `HDOS_DM_SCHEMA` | `hdos_dm` | Mart đã tổng hợp (visits_by_department, flow_daily…) |
| `HDOS_SILVER_DM_SCHEMA` | `iceberg.hdos_silver` | Nguồn các drawer phân trang |
| `HDOS_SILVER_DM_TIME_VARCHAR` | `0` | `1` nếu cột time_* là VARCHAR ISO (mart partner) |
| `HDOS_POLARIS_SILVER_SCHEMA` | `polaris_silver.hdos_dm` | Nguồn `/clinic-rooms` |

Ví dụ trỏ các drawer về mart partner:
```bash
HDOS_SILVER_DM_SCHEMA=polaris_silver.hdos_dm HDOS_SILVER_DM_TIME_VARCHAR=1 \
uvicorn app.main:app --reload
```

### b) Sửa `app/core/sources.py`

`Source(schema, time_is_varchar)` mô tả một nguồn:
- `schema`: tên đủ `catalog.namespace` (vd `iceberg.hdos_silver`).
- `time_is_varchar`: `True` nếu cột `time_*` là VARCHAR ISO → tự bọc
  `from_iso8601_timestamp(nullif(col,''))` khi gọi `source.ts(col)`.

`default_kcb_sources()` dựng bộ 4 nguồn (`silver`, `silver_dm`, `polaris_silver`,
`dm`). Muốn thêm/đổi nguồn cho m01: sửa hàm này.

### c) Đổi cả engine (Trino → khác / mock để test)

Viết class mới theo interface `Database` (2 method `query`, `query_or`) trong
`app/core/database.py`, rồi trỏ `get_database()` trong
`app/modules/m01_kham_chua_benh/dependencies.py` sang class đó. Router/service/repo
không phải sửa.

## 5. Thêm một nghiệp vụ mới (end-to-end)

Ví dụ thêm endpoint `GET /api/v1/m01/vd-nghiep-vu`.

1. **Tạo folder** `app/modules/m01_kham_chua_benh/features/vd_nghiep_vu/` với
   `__init__.py` rỗng.
2. **`schemas.py`** — Pydantic response model (kế thừa `ApiModel` ở `common`, hoặc
   re-export model chia sẻ). Field giữ **snake_case** đúng tên FE đang đọc; trường
   có thể null → `Optional`.
3. **`repository.py`** — class `VdNghiepVuRepository(BaseKcbRepository)` chứa câu SQL,
   trả `list[dict]`/`tuple`. Dùng `self.silver/self.silver_dm/…` và fragment có sẵn
   (`self._ngay_dk_dm`, `self._cho_phut_dm`, `self._count`…).
4. **`service.py`** — class `VdNghiepVuService`, nhận repo qua `__init__`. Làm sạch
   input (`gold.safe_date/safe_str/safe_limit`), gọi repo, dựng shape cuối, fallback
   `data.*` nếu cần.
5. **`router.py`** — `router = APIRouter()`,
   `get_service = service_provider(VdNghiepVuRepository, VdNghiepVuService)`,
   `@router.get("/vd-nghiep-vu", response_model=...)` gọi `svc.<method>()`.
6. **Đăng ký** ở `app/modules/m01_kham_chua_benh/router.py`: import `router as vd`,
   thêm vào tuple include.

> Nghiệp vụ **thuần mock** (không đọc Trino) thì bỏ `repository.py`, service trả thẳng
> `data.*` (xem `features/forecast/`).

## 6. Quy ước quan trọng

- **An toàn SQL:** không bao giờ f-string thẳng input người dùng. Ngày →
  `gold.safe_date`, chuỗi tìm kiếm → `gold.safe_str`, limit → `gold.safe_limit`
  (làm ở **service**, trước khi đưa xuống repository).
- **Cột thời gian:** dùng `source.ts(col)` thay vì viết `from_iso8601_timestamp`
  cứng — nó tự xử theo `time_is_varchar` của nguồn.
- **Tên trường trả về giữ nguyên** như bản cũ để front-end không phải sửa
  (đặt `AS` trong SQL hoặc map ở service).
- **response_model lenient:** model kế thừa `ApiModel` (`extra="allow"`), field dễ
  null để **mock fallback** không làm vỡ validate.

## 7. Kiểm tra nhanh trước khi commit

```bash
cd kafka-flink/hdos-serving
python -m compileall -q app/core app/modules/m01_kham_chua_benh   # cú pháp
# Đếm route qua OpenAPI:
python - <<'PY'
from fastapi import FastAPI
from app.modules.m01_kham_chua_benh import router as agg
app = FastAPI(); app.include_router(agg.router)
print(sorted(p for p in app.openapi()["paths"] if "m01" in p))
PY
```

Sau đó rebuild container và smoke-test vài endpoint qua `/docs`.
