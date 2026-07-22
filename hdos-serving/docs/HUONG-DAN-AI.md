# SPEC cho AI — Tạo nghiệp vụ trong hdos-serving (kiến trúc vertical slice)

Đọc file này TRƯỚC khi thêm/sửa endpoint trong `app/modules/m01_kham_chua_benh/`.
Đây là hợp đồng để tái tạo đúng khuôn. Tuân thủ chính xác template + quy tắc dưới.
Bản cho người: [`HUONG-DAN-NGUOI.md`](./HUONG-DAN-NGUOI.md).

## 0. Bất biến (KHÔNG được vi phạm)

1. Luồng phụ thuộc 1 chiều: `router → service → repository → Database`.
2. **SQL chỉ ở `repository.py`.** Service/router không có chuỗi SQL.
3. **Business logic ở `service.py`** (dựng card, tính status, envelope, fallback mock,
   làm sạch input). Repository chỉ chạy SQL, trả dữ liệu thô.
4. **Router mỏng**: chỉ khai báo route + `Query(...)` + `response_model`, gọi 1 method service.
5. Nguồn dữ liệu chỉ đến từ `app/core/sources.py` (inject qua repository). Không hard-code
   tên schema trong feature; dùng `self.silver/self.silver_dm/self.polaris_silver/self.dm`.
6. **An toàn SQL:** mọi input người dùng qua `gold.safe_date/safe_str/safe_limit` ở
   service TRƯỚC khi xuống repository. Không f-string thẳng input vào SQL.
7. **Giữ nguyên tên trường JSON** như FE đang đọc (đặt `AS` trong SQL hoặc map ở service).
8. Mỗi **nghiệp vụ = 1 endpoint = 1 folder** trong `features/`.

## 1. Cấu trúc 1 nghiệp vụ

```
features/<ten_nghiep_vu>/          # snake_case
├── __init__.py                    # rỗng
├── schemas.py                     # Pydantic response model (hoặc re-export từ common)
├── repository.py                  # class <Ten>Repository(BaseKcbRepository) — chỉ SQL
├── service.py                     # class <Ten>Service — business logic
└── router.py                      # APIRouter + 1 route
```

Nghiệp vụ **thuần mock** (không đọc Trino): BỎ `repository.py`, service trả `data.*`
(mẫu: `features/forecast/`).

## 2. Quy tắc đặt tên (suy diễn cơ học)

Cho endpoint path `X` (vd `/silver/visits-by-department`):

- Folder = path bỏ dấu `/`, đổi `-` và `/` thành `_`: `silver_visits_by_department`.
- Class = PascalCase của folder + hậu tố: `SilverVisitsByDepartmentRepository`,
  `SilverVisitsByDepartmentService`.
- Hàm route = snake_case của folder: `def silver_visits_by_department(...)`.
- `response_model` = model trong `schemas.py` của feature đó.

## 3. Đường dẫn import (tính từ `features/<ten>/<file>.py`)

```python
from app.shared import gold                      # safe_date/safe_str/safe_limit
from app.shared.trino_client import dmy          # format ngày cho trend (nếu cần)
from ... import data                             # mock fallback (module .data)
from ...dependencies import service_provider     # DI helper
from ...common.repository import BaseKcbRepository
from ...common.status import status              # phân loại info/warning/critical
from ...common.pagination import envelope        # đóng gói phân trang
from ...common.schemas import ApiModel, KpiCard, VisitByDepartment, FlowDaily, \
    ExamVisitRow, ExamVisitWithWait, Page, ExamVisitsWithWaitPage
from . import schemas                            # trong router
from .repository import <Ten>Repository          # trong router/service
from .service import <Ten>Service                # trong router
```

`...` = package module (`m01_kham_chua_benh`); `..` = `features`; `.` = feature.

## 4. Tài nguyên dùng chung có sẵn ở `common/`

**`common/repository.py` → `BaseKcbRepository`** (kế thừa để có sẵn):
- `self.silver / self.silver_dm / self.polaris_silver / self.dm` — 4 `Source`.
  Mỗi Source có `.table(name)` → `"schema.name"`, và `.ts(col)` → biểu thức timestamp
  (tự bọc `from_iso8601_timestamp(nullif(col,''))` nếu nguồn varchar).
- `self._q(sql, fallback)` — chạy query, lỗi → trả fallback.
- `self._count(frm, where)` — đếm tổng cho phân trang.
- `self._ngay_dk_dm(col)` → `date(...)` ngày đăng ký trên SILVER_DM.
- `self._cho_phut_dm(alias)` → phút chờ (COALESCE current_timestamp) trên SILVER_DM.
- `self._cho_phut_silver` (property) → phút chờ trên SILVER (timestamp thật).
- `self._ngay_moi_silver` (property) → subquery ngày mới nhất trên SILVER.
- `self._ngay_moi_nhat(table)` / `self._ngay_filter_dm(table, ngay)` → cho mart DM.

**`common/status.py` → `status(key, value)`**: key `cho_kham_tb` (15,30),
`cho_max` (60,120); khác → `"info"`.

**`common/pagination.py` → `envelope(items, total, page, page_size, **extra)`**:
trả `{items, page, page_size, total, total_pages, **extra}`.

**`common/schemas.py`** (model CHIA SẺ — re-export, đừng định nghĩa lại):
`ApiModel` (base, `extra="allow"`), `KpiCard`, `VisitByDepartment`, `FlowDaily`,
`ExamVisitRow`, `ExamVisitWithWait`, `Page`, `ExamVisitsWithWaitPage`.

## 5. Quy tắc schema (Pydantic)

- Model kế thừa `ApiModel` (đã có `model_config = ConfigDict(extra="allow")`).
- Trường có thể vắng/null (mock hoặc mart thiếu) → `Optional`, default `None`/`0`.
- KPI `value`: `int | float | str` (mock có card ghép chuỗi).
- Alias FE cần (vd key `from`): `Field(default=None, alias="from")` → FastAPI xuất
  đúng `"from"` (response_model_by_alias mặc định True).
- Model dùng cho >1 endpoint (vd biến thể silver) → đặt ở `common/schemas.py`, feature
  chỉ `from ...common.schemas import X` rồi `__all__ = ["X"]`.

## 6. TEMPLATE (copy, thay `<...>`)

### `schemas.py` — trường hợp model riêng
```python
"""Contract /<endpoint> (riêng nghiệp vụ này)."""

from ...common.schemas import ApiModel


class <Ten>Row(ApiModel):
    field_a: str
    field_b: int | None = None
```

### `schemas.py` — re-export model chia sẻ
```python
"""Contract /<endpoint> — dùng <Model> chia sẻ."""

from ...common.schemas import <Model>

__all__ = ["<Model>"]
```

### `repository.py`
```python
"""Truy vấn /<endpoint> — <nguồn>."""

from ...common.repository import BaseKcbRepository


class <Ten>Repository(BaseKcbRepository):
    def <method>(self, <thamso_da_lam_sach>):
        src = self.silver_dm            # hoặc self.silver / self.polaris_silver / self.dm
        where = "WHERE ..."             # ghép từ tham số ĐÃ safe_*
        return self._q(
            f"SELECT ... AS ten_fe "
            f"FROM {src.table('fact_kham_chua_benh')} "
            f"{where}", [])             # fallback: [] (list) hoặc None (dict/scalar)
```

### `service.py`
```python
"""Business logic /<endpoint>."""

from app.shared import gold

from .repository import <Ten>Repository


class <Ten>Service:
    def __init__(self, repo: <Ten>Repository):
        self.repo = repo

    def <method>(self, ngay, limit):
        return self.repo.<method>(
            gold.safe_date(ngay, "ngay"),
            gold.safe_limit(limit, 50))
```

### `service.py` — nghiệp vụ phân trang
```python
from app.shared import gold
from ...common.pagination import envelope
from .repository import <Ten>Repository


class <Ten>Service:
    def __init__(self, repo): self.repo = repo

    def <method>(self, page, page_size, trang_thai, q, ngay):
        ngay_resolved = gold.safe_date(ngay, "ngay") if ngay else None
        items, total = self.repo.<method>(
            page_size, (page - 1) * page_size, trang_thai,
            gold.safe_str(q) if q else None, ngay_resolved)
        return envelope(items, total, page, page_size, ngay=ngay_resolved)
```

### `router.py`
```python
"""HTTP /<endpoint>."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import <Ten>Repository
from .service import <Ten>Service

router = APIRouter()
get_service = service_provider(<Ten>Repository, <Ten>Service)


@router.get("/<endpoint>", response_model=<schemas.Model | list[schemas.Model]>)
def <ham_route>(
    ngay: str | None = Query(None, description="Ngày YYYY-MM-DD; bỏ trống = ..."),
    svc: <Ten>Service = Depends(get_service),
):
    """<mô tả ngắn>."""
    return svc.<method>(ngay)
```

### `router.py` — nghiệp vụ thuần mock (không repo)
```python
from fastapi import APIRouter, Depends
from . import schemas
from .service import <Ten>Service

router = APIRouter()

def get_service() -> <Ten>Service:
    return <Ten>Service()

@router.get("/<endpoint>", response_model=schemas.<Model>)
def <ham_route>(svc: <Ten>Service = Depends(get_service)):
    return svc.<method>()
```

## 7. Đăng ký vào aggregator (BẮT BUỘC)

Sửa `app/modules/m01_kham_chua_benh/router.py`:
1. Thêm import: `from .features.<ten>.router import router as <ten>`.
2. Thêm `<ten>` vào tuple trong vòng `for _sub in (...)`.

KHÔNG cần sửa `app/main.py` (nó include `m01.router` — tức aggregator).

## 8. Thêm nguồn dữ liệu mới (nếu nghiệp vụ cần schema khác)

Trong `app/core/sources.py`: thêm field vào `KcbSources` + set trong
`default_kcb_sources()` bằng `Source("<catalog.namespace>", time_is_varchar=<bool>)`.
Rồi dùng `self.<ten_nguon>` trong repository. Cho phép override qua ENV nếu cần
(theo mẫu `os.environ.get(...)`).

## 9. Checklist tự kiểm (chạy trước khi báo xong)

```bash
cd kafka-flink/hdos-serving
python -m compileall -q app/core app/modules/m01_kham_chua_benh
python - <<'PY'
from fastapi import FastAPI
from app.modules.m01_kham_chua_benh import router as agg
app = FastAPI(); app.include_router(agg.router)
paths = sorted(p for p in app.openapi()["paths"] if "m01" in p)
print(len(paths), "routes"); print("\n".join(paths))
# validate mock fallback nếu nghiệp vụ có fallback:
# from pydantic import TypeAdapter; TypeAdapter(list[Model]).validate_python(data.X)
PY
```

Điều kiện PASS: compile OK · endpoint mới xuất hiện trong danh sách paths ·
(nếu có fallback) mock validate được với response_model.

## 10. LỖI THƯỜNG GẶP — tránh

- Viết SQL trong service/router → SAI. SQL chỉ ở repository.
- `from_iso8601_timestamp` cứng trong feature → dùng `source.ts(col)`.
- Quên đăng ký sub-router ở aggregator → route không xuất hiện.
- response_model quá chặt (thiếu Optional/`extra`) → mock fallback ném 500.
- f-string input người dùng thẳng vào SQL → thiếu `gold.safe_*`.
- Định nghĩa lại model đã có ở `common/schemas.py` → phải re-export, không copy.
- Không dùng lại fragment `BaseKcbRepository` → lặp SQL, lệch hành vi.
