# Kiến trúc tổng quan HDOS — hệ thống chạy như thế nào

> Ảnh trong file này vẽ bằng **Mermaid**, GitHub/GitLab và VS Code render thẳng thành
> hình, không cần file PNG kèm theo. Sửa hình = sửa chữ trong khối `mermaid`.

Trạng thái được mô tả: **05/08/2026**, dựng từ `docker-compose.yaml`, `hdos-serving/app/`,
`hdos-v3/src/` và [`QUY-TRINH-END-TO-END.md`](./QUY-TRINH-END-TO-END.md).

HDOS hôm nay là **một luồng thẳng, không có bộ điều phối**: bên thứ ba POST dữ liệu vào
`hdos-serving`, API ghi song song hai nơi — NDJSON thô để đối soát và bảng Iceberg có kiểu
để query — rồi cũng chính API đó đọc ngược qua Trino và trả JSON cho dashboard.
Toàn bộ kho dữ liệu nằm trên máy khác; stack chạy hằng ngày **không giữ trạng thái nào**.

⚠️ `hdos/CLAUDE.md` và [`slides-architecture.md`](./slides-architecture.md) còn mô tả kiến trúc
**trước 27/07/2026** (Spark · Kafka · Flink · Airflow · dbt · Medallion bronze→silver→gold).
Phần đó đã gỡ hết — xem mục [7](#7-những-gì-đã-gỡ-bỏ).

---

## 1. Vòng dữ liệu đầy đủ

Ghi và đọc là **hai đường tách rời**, chỉ gặp nhau ở kho dữ liệu trên máy `.66`.
Không chặng nào gọi ngược lên chặng trước.

```mermaid
flowchart LR
    HIS["Bên thứ ba - HIS<br/>tools/simulator.py"]

    subgraph GHI["ĐƯỜNG GHI"]
        direction TB
        ING["ingest/router.py<br/>validate ALL-OR-NOTHING"]
        RAW["RAW · NDJSON<br/>chỉ nối thêm"]
        SIL["SILVER · Iceberg<br/>upsert theo khoá chính"]
        ING -->|boto3| RAW
        ING -->|PyIceberg| SIL
    end

    subgraph KHO["KHO — máy .66"]
        direction TB
        MINIO["MinIO<br/>bucket hdos-warehouse"]
        POLARIS["Polaris — catalog<br/>hdos_silver"]
        GOLD["Gold partner - CHỈ ĐỌC<br/>polaris.hdos_dw"]
        MINIO -.- POLARIS
    end

    subgraph DOC["ĐƯỜNG ĐỌC"]
        direction TB
        TRINO["Trino 435<br/>engine SQL duy nhất"]
        API["hdos-serving · 8 worker<br/>cache L1 + L2, TTL 60s"]
        FE["Front-end hdos-v3<br/>React 19 · React Query"]
        TRINO -->|list of dict| API
        API -->|JSON :8000| FE
    end

    HIS -->|POST /api/v1/ingest| ING
    RAW --> MINIO
    SIL --> POLARIS
    POLARIS -->|silver của ta| TRINO
    GOLD -->|gold của partner| TRINO

    classDef ours fill:#E2EEEB,stroke:#0E7368,color:#131A18
    classDef partner fill:#F3EADA,stroke:#9A6612,color:#131A18
    class ING,SIL,POLARIS,API ours
    class GOLD partner
```

Chi tiết từng khối trong hình:

| Khối | Nói rõ hơn |
|---|---|
| `ingest/router.py` | Pydantic validate cả lô: sai một dòng thì trả 422 cho **cả lô**, không nhận một nửa. Lô tối đa 50.000 dòng, có header `X-API-Key` |
| RAW · NDJSON | `hdos-raw/<table>/ingest_date=YYYY-MM-DD/` — chỉ nối thêm, là nguồn sự thật để replay và đối soát. `hdos-raw-seed/` là prefix riêng cho dữ liệu mock |
| SILVER · Iceberg | `hdos_silver.<table>`, Parquet có kiểu, upsert theo khoá chính |
| MinIO `.66` | Nơi file thật nằm; Polaris chỉ giữ metadata trỏ vào đây |
| Trino | Ba catalog cho ba nguồn: `hdos_silver` · `polaris` · `polaris_silver`. Không giữ dữ liệu, chỉ đọc Parquet qua S3 |
| hdos-serving | 8 worker uvicorn, `router → service → repository`, cache L1 trong tiến trình + L2 Redis dùng chung |
| Front-end | 24 feature, mỗi feature một màn: `api Zod → service → hook React Query → component` |

**Đọc hình này thế nào:** khối viền xanh là dữ liệu/code của HDOS, khối viền vàng là
của partner mà HDOS **chỉ được đọc**, không ghi.

---

## 2. Chín chặng của một con số

Đánh số vì đây là **chuỗi có thứ tự thật**. Thêm một card mới trên dashboard = lặp lại
đúng chín bước này.

| # | Ở đâu | Làm gì |
|---|---|---|
| 1 | bên gửi | POST một lô JSON vào `/api/v1/ingest/<table>` |
| 2 | `ingest/router.py` | validate toàn lô bằng Pydantic — sai một dòng thì từ chối cả lô, không nhận một nửa |
| 3a | `ingest/storage.py` | ghi NDJSON vào raw zone, chỉ nối thêm — nguồn sự thật để phát lại |
| 3b | `ingest/silver.py` | upsert vào bảng Iceberg `hdos_silver` theo khoá chính, có kiểu dữ liệu |
| 4 | Trino | nơi **duy nhất** chạy SQL; ba catalog cho ba nguồn khác nhau |
| 5 | `repository.py` | chỉ SQL, trả `list[dict]`; tên schema lấy từ `app/core/sources.py` nên đổi nguồn bằng ENV, không sửa SQL |
| 6 | `service.py` | làm sạch tham số, dựng card/envelope, quyết định khi nào rơi về mock |
| 7 | `router.py` | khai route + `response_model` — hợp đồng với front-end nằm ở đây |
| 8 | front-end | api parse Zod → service đổi tên trường → hook React Query giữ cache → component vẽ |
| 9 | màn hình | con số hiện lên card, ví dụ M01 "Điều hành Khám chữa bệnh" |

Một lần front-end hỏi số, kèm cả nhánh cache:

```mermaid
sequenceDiagram
    autonumber
    participant FE as Front-end
    participant R as router.py
    participant S as service.py
    participant Q as repository.py
    participant C as cache L1+L2
    participant T as Trino

    FE->>R: GET /api/v1/m01/... kèm filter ngày
    R->>S: tham số đã validate
    S->>Q: gọi hàm truy vấn
    Q->>C: tra theo NGUYÊN VĂN câu SQL
    alt còn hạn trong 60s
        C-->>Q: trả kết quả cũ, không chạm Trino
    else hết hạn hoặc chưa có
        Q->>T: chạy SQL
        T-->>Q: list of dict
        Q->>C: ghi lại, TTL 60s
    end
    Q-->>S: dòng dữ liệu
    S-->>R: card/envelope đã dựng, có thể là số fallback
    R-->>FE: JSON đúng response_model
```

Hai quy tắc bao trùm: **luồng một chiều**, và **mỗi chặng chỉ làm một việc** — SQL chỉ ở
repository, logic chỉ ở service, HTTP chỉ ở router, đổi tên trường chỉ ở FE service.

---

## 3. Ba tầng số liệu và thứ tự rơi

Chỗ dễ hiểu nhầm nhất: một card **không báo lỗi** khi tầng trên trống — nó **rơi xuống
tầng dưới**. Xoá sạch silver mà dashboard vẫn có số là chuyện bình thường.

```mermaid
flowchart LR
    A["ƯU TIÊN 1 — Silver của HDOS<br/>hdos_silver, do ingest của ta ghi<br/>có gì thật thì lấy ở đây"]
    B["ƯU TIÊN 2 — Mart gold của partner<br/>polaris.hdos_dw · polaris_silver.hdos_dm<br/>số đã tổng hợp sẵn, ta chỉ đọc"]
    C["ƯU TIÊN 3 — Mock trong code<br/>hằng số trong service/data.py<br/>màn hình không bao giờ trắng"]
    A -->|trống| B
    B -->|trống| C

    classDef ours fill:#E2EEEB,stroke:#0E7368,color:#131A18
    classDef partner fill:#F3EADA,stroke:#9A6612,color:#131A18
    class A ours
    class B partner
```

**Hệ quả:** *số vẫn hiện* ≠ *dữ liệu thật đã vào*. Muốn biết card đang ăn tầng nào thì phải
soi thẳng bằng Trino, đừng tin màn hình. Đây cũng là lý do một thay đổi ở tầng ingest có thể
"không thấy tác dụng gì".

---

## 4. Chạy ở đâu — ba máy, ba vai

```mermaid
flowchart LR
    subgraph M60["192.168.100.60 — CHẠY APP, KHÔNG GIỮ DỮ LIỆU"]
        direction TB
        FE["hdos-fe nginx<br/>cổng 333"]
        API["hdos-serving<br/>cổng 8000 · /api/v1"]
        TR["trino<br/>cổng 8080"]
        RD["hdos-redis<br/>cache L2, không mở cổng ra host"]
        SIM["hdos-sim<br/>simulator, dựng lại mỗi nửa đêm"]
        FE --> API
        API --> TR
        API --- RD
        SIM -->|POST /ingest| API
    end

    subgraph M66["192.168.100.66 — KHO"]
        direction TB
        MN["MinIO — Parquet + NDJSON"]
        PL["Polaris — catalog Iceberg"]
    end

    subgraph M55["192.168.100.55 — NGOÀI ĐƯỜNG DỮ LIỆU"]
        SYS["System Service :3014<br/>tài khoản, phân quyền"]
    end

    TR -->|đọc file Parquet qua S3| MN
    TR -->|hỏi metadata qua REST| PL
    API -->|PyIceberg ghi silver| PL
    FE -->|nginx proxy /system-api| SYS

    classDef ours fill:#E2EEEB,stroke:#0E7368,color:#131A18
    class API,PL ours
```

- **Không container nào có volume** → `docker compose down -v` trên `.60` vô hại, không mất gì.
  Đổi lại: mọi thứ đáng giá đều nằm ở `.66`.
- `.60` là **máy dùng chung nhiều dự án** → không bao giờ `docker prune`; lọc theo label của
  compose project.
- Đăng nhập/phân quyền đi đường riêng qua `.55`, **không dính** đường dữ liệu.

---

## 5. Từng thành phần giữ vai gì

| Thành phần | Vai trò | Mất nó thì sao |
|---|---|---|
| `hdos-serving` | FastAPI, vừa nhận ingest vừa phục vụ dashboard — 23 router: M01–M21 + dashboard + ingest | Đứng cả hệ thống: không nhận được dữ liệu, dashboard trắng |
| Trino | Engine SQL duy nhất, mọi endpoint nghiệp vụ hỏi qua đây | Dashboard chết, nhưng ingest vẫn ghi bình thường |
| Polaris `.66` | Catalog Iceberg — sổ sách bảng nào, snapshot nào, file nào | File còn nguyên trên MinIO nhưng không bảng nào đọc được nữa |
| MinIO `.66` | Chứa raw NDJSON và toàn bộ file Parquet | Mất dữ liệu thật — nơi **duy nhất** không dựng lại được |
| Redis | Cache L2 chung cho 8 worker, TTL 60s, `maxmemory` + LRU, không volume | Chỉ chậm hơn: app tự rơi về cache trong tiến trình |
| `hdos-v3` | React 19, mỗi màn là một feature khép kín: api / service / hook / component | Không ai xem được số; API vẫn gọi trực tiếp được qua `/docs` |
| `tools/simulator.py` | Bơm dữ liệu demo theo nhân quả — **chỉ thêm sự kiện, không xoá** | Không ảnh hưởng hệ thống, chỉ hết dữ liệu mới cho demo |
| `hdos-sim` | Container chạy simulator NGÀY QUA NGÀY (`tools/sim_daily.sh`): bù nhịp đầu ngày rồi lặp 30s/nhịp, **dựng lại tiến trình mỗi nửa đêm** vì simulator chốt `date.today()` lúc import | Dashboard đứng lại ở dữ liệu của ngày cuối cùng nó chạy |

---

## 6. Bốn cái bẫy của kiến trúc này

Đều là **hệ quả trực tiếp** của các lựa chọn ở trên, không phải lỗi ngẫu nhiên.

| Bẫy | Vì sao có | Xử lý |
|---|---|---|
| **Bơm xong, số chưa đổi ngay** | TTL 60s là đánh đổi có chủ ý giữa tốc độ đọc và độ tươi | Chờ một phút, hoặc đặt `HDOS_QUERY_CACHE_TTL=0` khi đang kiểm chứng |
| **Mỗi lần POST đẻ một snapshot** | PyIceberg commit từng lô → bảng vụn thành hàng trăm file nhỏ, API chậm dần thấy rõ | Cron gộp file 02:00 hằng đêm; việc này trước do Spark làm, Spark đã gỡ |
| **Máy chạy UTC, phiên Trino giờ VN** | Lệch 420 phút làm mọi "phút chờ", TAT, thời gian nằm viện sai hết | Dấu hiệu: dòng seed và dòng vừa bơm cho kết quả khác kiểu nhau |
| **Container healthy ≠ code mới đã chạy** | `.60` từng tụt hậu 33 file so với repo mà vẫn xanh hết | So md5 cả cây file; đừng tin trạng thái container và biến môi trường |

---

## 7. Những gì đã gỡ bỏ

Bản đồ này **gọn hơn nhiều người nhớ**, vì lần thu gọn 27/07/2026 đã cắt hẳn tầng data
platform cũ. Lịch sử git còn giữ, tài liệu còn để tra cứu, nhưng **không còn code tương ứng
trong repo** — gặp mô tả nào nhắc tới chúng thì đó là mô tả cũ.

~~Spark batch JDBC từ HIS~~ · ~~Debezium → Kafka → Flink CDC~~ · ~~Airflow điều phối~~ ·
~~dbt test~~ · ~~MinIO cục bộ~~ · ~~iceberg-rest cục bộ~~ · ~~Postgres catalogdb~~ · ~~tầng bronze~~

Cái thay thế chúng đơn giản hơn hẳn: **một API nhận dữ liệu trực tiếp**. Đổi lại, HDOS
không còn tự kéo dữ liệu về được — bên thứ ba phải chủ động đẩy sang, và tầng gold thì
đọc nhờ của partner.

---

## Đọc tiếp

| Tài liệu | Đi sâu vào |
|---|---|
| [`QUY-TRINH-END-TO-END.md`](./QUY-TRINH-END-TO-END.md) | Xương sống: cả vòng dữ liệu kèm code mẫu M01 và công thức viết tiếp |
| [`ingest-dimension-api.md`](./ingest-dimension-api.md) | Cách bên thứ ba bắn dữ liệu sang |
| [`../../hdos-serving/docs/BANG-DU-LIEU-INGEST.md`](../../hdos-serving/docs/BANG-DU-LIEU-INGEST.md) | Từ điển trường của từng bảng ingest + `curl` mẫu |
| [`api-frontend.md`](./api-frontend.md) | Hợp đồng API cho FE: field nào THẬT, field nào mock |
| [`gold-catalog.md`](./gold-catalog.md) | 35 bảng gold trên Polaris: dim/fact/mart, số dòng, khoá, bẫy |
| [`dimensional-model.md`](./dimensional-model.md) | Star schema: dim/fact, hạt, quan hệ |
