# Công thức viết code — hdos-serving (m01)

Tài liệu thực hành: "muốn làm X thì viết code thế nào", kèm ví dụ code THẬT trong
source. Nền tảng kiến trúc xem [`HUONG-DAN-NGUOI.md`](./HUONG-DAN-NGUOI.md); spec
cho AI xem [`HUONG-DAN-AI.md`](./HUONG-DAN-AI.md).

Nhắc lại 4 nguồn có sẵn trong mọi repository (kế thừa `BaseKcbRepository`):

| Thuộc tính | Schema mặc định | Cột time_* | Dùng cho |
|---|---|---|---|
| `self.silver` | `hdos_silver.hdos_silver` | timestamp thật | KPI, các endpoint `/silver/*` |
| `self.silver_dm` | `hdos_silver.hdos_silver` (đổi qua ENV) | tuỳ ENV | các drawer phân trang |
| `self.polaris_silver` | `polaris_silver.hdos_dm` | **VARCHAR ISO** | `/clinic-rooms` |
| `self.dm` | `polaris.hdos_dm` | (mart đã tổng hợp) | visits_by_department, flow_daily… |

> **Có sẵn nguồn thứ 5, không bật:** catalog `hdos_raw` trỏ bucket raw của partner
> (`hdos_raw.hdos` → `s3://raw/rest/hdos/<bảng>`, 63 bảng trùng tên bảng silver,
> cột time_* là timestamptz). Bật bằng `HDOS_SILVER_SCHEMA=hdos_raw.hdos`. Đã thử
> 13/08/2026 rồi trả lại ngay: dữ liệu bên đó dừng ở 27/07 nên mọi card "hôm nay"
> ra 0, và đường GHI vẫn vào hdos_silver nên bơm dữ liệu mới không lên dashboard.

Mỗi nguồn là một `Source` với 2 method:
- `src.table("fact_kham_chua_benh")` → `"hdos_silver.hdos_silver.fact_kham_chua_benh"`.
- `src.ts("f.time_dang_ky_kham")` → cột đó dưới dạng **timestamp**:
  - nguồn timestamp: trả nguyên `f.time_dang_ky_kham`.
  - nguồn varchar: trả `from_iso8601_timestamp(nullif(f.time_dang_ky_kham, ''))`.

> **Chìa khoá:** viết SQL bằng `src.table()` và `src.ts()` thì **đổi nguồn không phải
> sửa SQL** — chỉ đổi `src` là xong (xem Công thức 2).

---

## Công thức 1 — Thêm 1 method truy vấn vào repository đã có

Ví dụ: thêm "đếm số ca cấp cứu theo khoa hôm nay" vào nghiệp vụ `kpis`.

Sửa `features/kpis/repository.py`, thêm method (không đụng file khác nếu chỉ dùng nội bộ):

```python
class KpisRepository(BaseKcbRepository):
    # ... các method cũ ...

    def emergency_by_department_today(self):
        return self._q(
            f"SELECT ma_phong_ban, count(*) AS so_ca "
            f"FROM {self.silver.table('fact_kham_chua_benh')} "
            f"WHERE date(time_dang_ky_kham) = current_date AND is_ca_cap_cuu = true "
            f"GROUP BY ma_phong_ban ORDER BY so_ca DESC",
            [])   # fallback [] khi Trino lỗi → không 500
```

Gọi trong `features/kpis/service.py`:

```python
rows = self.repo.emergency_by_department_today()   # list[dict]
```

**Nhớ:** SQL chỉ ở repository. `self._q(sql, fallback)` tự nuốt lỗi. Dùng `[]` cho
kết quả list, `None` cho kết quả 1 dòng/scalar.

---

## Công thức 2 — Đổi 1 query từ iceberg sang polaris (KHÔNG sửa SQL)

Đây là câu hỏi chính. Có 3 tình huống:

### 2a. Query đã viết theo `src.table()/src.ts()` → đổi đúng 1 dòng

Ví dụ repository đang đọc iceberg:

```python
def thong_ke(self):
    src = self.silver                      # ← iceberg.hdos_silver (timestamp)
    return self._q(
        f"SELECT count(*) AS n, "
        f"       avg(date_diff('minute', {src.ts('time_dang_ky_kham')}, "
        f"                              {src.ts('time_bat_dau_kham')})) AS cho_tb "
        f"FROM {src.table('fact_kham_chua_benh')} "
        f"WHERE date({src.ts('time_dang_ky_kham')}) = current_date", None)
```

Muốn đọc **polaris** thay vì iceberg — đổi đúng 1 dòng:

```python
    src = self.polaris_silver              # ← polaris_silver.hdos_dm (varchar ISO)
```

Không phải sửa gì khác: `src.table(...)` tự đổi schema; `src.ts(...)` tự bọc
`from_iso8601_timestamp(...)` vì `polaris_silver` khai báo `time_is_varchar=True`.

### 2b. Query đang viết cột thời gian "trần" (chưa dùng `ts()`) → làm nó "di động" trước

Nhiều query cũ (vd `kpis`) viết thẳng `time_dang_ky_kham` vì biết chắc đọc iceberg
(timestamp). Nếu muốn nó chạy được trên cả 2 nguồn, đổi cột thời gian sang `src.ts()`:

```python
# TRƯỚC (chỉ đúng với iceberg timestamp):
f"WHERE date(time_dang_ky_kham) = current_date"

# SAU (chạy được cả iceberg lẫn polaris varchar):
src = self.silver   # hoặc self.polaris_silver
f"WHERE date({src.ts('time_dang_ky_kham')}) = current_date"
```

Sau bước này, đổi nguồn chỉ còn là đổi `src` như 2a.

### 2c. Đổi nguồn cho CẢ NHÓM endpoint qua ENV (không sửa code)

`self.silver_dm` (các drawer phân trang) trỏ đâu là do ENV. Muốn nó đọc mart partner
polaris thay vì iceberg, đặt biến môi trường khi chạy container/uvicorn:

```bash
HDOS_SILVER_DM_SCHEMA=polaris_silver.hdos_dm \
HDOS_SILVER_DM_TIME_VARCHAR=1 \
uvicorn app.main:app --reload
```

`HDOS_SILVER_DM_TIME_VARCHAR=1` báo cột time_* là varchar → `src.ts()` tự bọc
`from_iso8601_timestamp`. Không sửa 1 dòng code nào.

---

## Công thức 3 — Thêm 1 NGUỒN mới (catalog/schema mới)

Ví dụ thêm nguồn `gold_v2 = "polaris.hdos_dw_v2"` (timestamp thật).

**B1.** `app/core/sources.py` — thêm field vào `KcbSources` và set trong factory:

```python
@dataclass(frozen=True)
class KcbSources:
    silver: Source
    silver_dm: Source
    polaris_silver: Source
    dm: Source
    gold_v2: Source              # ← thêm

def default_kcb_sources() -> KcbSources:
    silver = Source("iceberg.hdos_silver", time_is_varchar=False)
    return KcbSources(
        silver=silver,
        # ... các nguồn cũ ...
        gold_v2=Source(
            os.environ.get("HDOS_GOLD_V2_SCHEMA", "polaris.hdos_dw_v2"),
            time_is_varchar=False),   # cho phép override qua ENV
    )
```

**B2.** `app/modules/m01_kham_chua_benh/common/repository.py` — expose trong
`BaseKcbRepository.__init__`:

```python
def __init__(self, db, sources):
    self.db = db
    self.silver = sources.silver
    self.silver_dm = sources.silver_dm
    self.polaris_silver = sources.polaris_silver
    self.dm = sources.dm
    self.gold_v2 = sources.gold_v2      # ← thêm
```

**B3.** Dùng trong repository bất kỳ: `self.gold_v2.table("...")`, `self.gold_v2.ts("...")`.

---

## Công thức 4 — Thêm 1 nghiệp vụ mới HOÀN CHỈNH (4 file)

Ví dụ endpoint `GET /api/v1/m01/top-khoa` — top khoa đông lượt khám nhất hôm nay,
đọc từ iceberg silver. Tạo folder `features/top_khoa/` rồi 4 file:

**`features/top_khoa/__init__.py`** — rỗng.

**`features/top_khoa/schemas.py`**
```python
"""Contract /top-khoa."""

from ...common.schemas import ApiModel


class TopKhoa(ApiModel):
    ma_phong_ban: str
    ten_phong_ban: str | None = None
    so_luot: int = 0
```

**`features/top_khoa/repository.py`**
```python
"""Truy vấn /top-khoa — iceberg silver."""

from ...common.repository import BaseKcbRepository


class TopKhoaRepository(BaseKcbRepository):
    def top_khoa(self, limit: int):
        src = self.silver
        return self._q(
            f"SELECT f.ma_phong_ban, p.ten_phong_ban, count(*) AS so_luot "
            f"FROM {src.table('fact_kham_chua_benh')} f "
            f"JOIN {src.table('dim_phong_ban')} p ON p.ma_phong_ban = f.ma_phong_ban "
            f"WHERE date({src.ts('f.time_dang_ky_kham')}) = current_date "
            f"GROUP BY f.ma_phong_ban, p.ten_phong_ban "
            f"ORDER BY so_luot DESC LIMIT {limit}", [])
```

**`features/top_khoa/service.py`**
```python
"""Business logic /top-khoa."""

from app.shared import gold

from .repository import TopKhoaRepository


class TopKhoaService:
    def __init__(self, repo: TopKhoaRepository):
        self.repo = repo

    def top_khoa(self, limit) -> list[dict]:
        return self.repo.top_khoa(gold.safe_limit(limit, 10))
```

**`features/top_khoa/router.py`**
```python
"""HTTP /top-khoa."""

from fastapi import APIRouter, Depends, Query

from ...dependencies import service_provider
from . import schemas
from .repository import TopKhoaRepository
from .service import TopKhoaService

router = APIRouter()
get_service = service_provider(TopKhoaRepository, TopKhoaService)


@router.get("/top-khoa", response_model=list[schemas.TopKhoa])
def top_khoa(
    limit: int = Query(10, ge=1, le=100),
    svc: TopKhoaService = Depends(get_service),
):
    """Top khoa đông lượt khám nhất hôm nay."""
    return svc.top_khoa(limit)
```

**Đăng ký** — sửa `app/modules/m01_kham_chua_benh/router.py`:
```python
from .features.top_khoa.router import router as top_khoa
# ... trong tuple for _sub in (...):
    ..., top_khoa,
```

Xong. `main.py` không phải đụng.

---

## Công thức 5 — Chọn nguồn ĐỘNG theo tham số request

Ví dụ endpoint nhận `?nguon=iceberg|polaris`. Chọn `src` trong repository:

```python
class ViDuRepository(BaseKcbRepository):
    def thong_ke(self, nguon: str):
        src = self.polaris_silver if nguon == "polaris" else self.silver
        return self._q(
            f"SELECT count(*) AS n FROM {src.table('fact_kham_chua_benh')} "
            f"WHERE date({src.ts('time_dang_ky_kham')}) = current_date", None)
```

Service validate giá trị hợp lệ trước khi truyền xuống:
```python
def thong_ke(self, nguon):
    if nguon not in ("iceberg", "polaris"):
        nguon = "iceberg"
    return self.repo.thong_ke(nguon)
```

---

## Công thức 6 — Đổi hẳn engine (Trino → mock/DB khác) để test

Viết class theo interface `Database` (2 method) rồi trỏ `get_database()` sang nó.

**`app/core/database.py`** (hoặc file test riêng):
```python
class FakeDatabase:
    def __init__(self, data): self._data = data
    def query(self, sql): return self._data
    def query_or(self, sql, fallback): return self._data
```

Trong test, override dependency:
```python
from app.modules.m01_kham_chua_benh import dependencies as deps
app.dependency_overrides[deps.get_database] = lambda: FakeDatabase([{"n": 5}])
```

Repository/service/router KHÔNG phải sửa — đó là mục đích của interface.

---

## Những chỗ hay sai

- **Quên `src.ts()` cho cột thời gian** khi đọc nguồn varchar (polaris) →
  `date(varchar)` lỗi cast. Luôn bọc qua `src.ts()`.
- **Đổi `self.silver` → `self.polaris_silver` nhưng SQL vẫn viết cột trần** → phải
  chuyển cột thời gian sang `src.ts()` trước (Công thức 2b).
- **f-string input người dùng thẳng vào SQL** → dùng `gold.safe_date/safe_str/safe_limit`
  ở service.
- **Thêm nguồn mà quên expose ở `BaseKcbRepository.__init__`** → repository không thấy.
- **Quên đăng ký sub-router ở aggregator** → endpoint không xuất hiện.
