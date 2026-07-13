# Kế hoạch migrate Iceberg REST catalog → Apache Polaris

Trạng thái: **bản kế hoạch, chưa thực thi.** Đọc mục 1 trước khi làm bất cứ gì —
có một chuỗi nâng cấp bắt buộc mà nhiều người chỉ phát hiện khi đã đi được nửa đường.

---

## 0. Đang có gì / muốn gì

| | Hiện tại | Sau migrate |
|---|---|---|
| Catalog | `tabulario/iceberg-rest:latest` — **bản tham chiếu, không auth** | `apache/polaris:x.y.z-incubating` |
| Ai vào được `:8181` | **Bất kỳ ai** — tạo/xoá bảng thoải mái | Phải có OAuth2 client credentials |
| Phân quyền | **Không có** | RBAC: principal → principal-role → catalog-role → grant |
| Metadata store | Postgres `catalogdb` (JdbcCatalog) | Postgres (metastore riêng của Polaris) |
| Key MinIO | Root key nằm ở **9 chỗ** trong compose + hardcode trong `spark_session.py:16`, `cdc_common.py:12` | Tuỳ chế độ — xem mục 2 |

---

## 1. ⚠️ BLOCKER: migrate Polaris kéo theo nâng cấp 3 engine

Đây là phần đắt nhất, và **không né được**.

### Trino 435 → cần **479+**

`docker-compose.yaml:267` đang là `trinodb/trino:435`.

- `iceberg.rest-catalog.oauth2.scope` **chỉ có từ Trino 454**. Thiếu nó, Trino gửi
  `scope=catalog` và **Polaris từ chối** — không có cách lách.
- `fs.native-s3.enabled` + vended credentials cần **Trino 479+**.

Trino là engine chính của bạn (dbt + hdos-serving + Superset đều đi qua nó), nên nâng
Trino = phải test lại toàn bộ query gold + 63 dbt test.

### Iceberg 1.5.2 → cần **1.7+** (Polaris quickstart dùng 1.10.x)

`docker/spark/Dockerfile:10` và `docker/flink/Dockerfile:19` đều pin Iceberg **1.5.2**.
REST catalog + credential vending ở 1.5.2 chưa chín.

### Nâng Iceberg → **buộc phải nâng Flink**

Comment ngay trong `docker/flink/Dockerfile:18` đã ghi:
*"Iceberg Flink runtime 1.5.2 (phiên bản cuối hỗ trợ Flink 1.17)"*.

Nghĩa là: **nâng Iceberg ⇒ nâng Flink 1.17 → 1.18+** ⇒ **phải dựng lại và verify lại
toàn bộ job CDC `tb_patient`** vừa mới chạy được (kèm 2 cái bẫy đã biết: REPLICA
IDENTITY FULL, offset của Kafka Connect).

**Spark 3.5.1 thì ổn**, không phải đụng.

> **Ước lượng thật thà:** phần Polaris chỉ chiếm ~30% công sức. 70% còn lại là nâng
> Trino + Iceberg + Flink và test lại những thứ đang chạy tốt.

---

## 2. Quyết định lớn: credential vending có đáng theo đuổi không?

Đây là chỗ tôi **phải đính chính** so với lời giới thiệu ban đầu.

Credential vending (engine không giữ key MinIO, Polaris cấp credential tạm thời
theo từng bảng) là lợi ích lớn nhất của Polaris. Nhưng với **MinIO + Trino** thì nó
**rủi ro cao**:

- Vending dựa trên **STS AssumeRole**. MinIO có hỗ trợ STS, và
  [hướng dẫn chính thức Polaris + MinIO](https://polaris.apache.org/guides/minio/) có
  dùng `X-Iceberg-Access-Delegation=vended-credentials` với **Spark** → Spark thì được.
- Nhưng **Trino có bug đã biết về vended credentials**
  ([trinodb/trino#27416](https://github.com/trinodb/trino/issues/27416),
  [#25827](https://github.com/trinodb/trino/issues/25827)) — Spark tôn trọng credential
  vended, Trino thì có trường hợp không dùng và fail auth.
- Với storage không phải AWS, cách phổ biến là đặt `stsUnavailable: true` — nhưng khi đó
  **Polaris KHÔNG vend nữa**, client vẫn dùng static key. Tức là **mất đúng lợi ích chính**.

### Hai chế độ

**Chế độ A — vending thật (MinIO STS).**
Engine chỉ giữ Polaris client-id/secret, không giữ key MinIO.
→ Lợi ích tối đa, **nhưng Trino có thể không chạy được**. Rủi ro cao.

**Chế độ B — `stsUnavailable: true` + static key.**
Polaris làm catalog + RBAC; engine vẫn cầm key MinIO.
→ Được: catalog production-grade, RBAC ai được tạo/xoá/đọc bảng nào.
→ Không được: key MinIO vẫn nằm trong config engine.

### 👉 Khuyến nghị

**Đi chế độ B, cộng với siết quyền MinIO theo từng service.**

MinIO có IAM policy sẵn: tạo user riêng cho Trino (chỉ `GetObject` trên
`hdos-warehouse/hdos_gold/*`), cho Flink (chỉ ghi `hdos_bronze/*`), cho Spark (ghi cả 3
tầng). Việc này **làm được ngay hôm nay, không cần Polaris**, và nó xử lý đúng cái rủi
ro lớn nhất hiện tại — *mọi engine đang cầm chìa khoá vạn năng của toàn bộ object store*.

Kết hợp B + MinIO policy cho bạn ~90% lợi ích bảo mật mà không phải cược vào một
tính năng đang có bug ở Trino.

Chế độ A để dành cho sau, khi Trino fix xong vending.

---

## 3. Kiến trúc đích

```
                 ┌──────────────────────────────────────┐
                 │  Polaris  (apache/polaris:incubating) │
   OAuth2 ──────▶│  :8181/api/catalog   (Iceberg REST)  │
   client creds  │  :8181/api/management (RBAC)         │
                 └──────────────┬───────────────────────┘
                                │ metadata
                                ▼
                    Postgres  polaris_db  (metastore riêng,
                              KHÔNG dùng lại catalogdb)
   Data plane (chế độ B):
   Spark / Flink / Trino ──── static key riêng từng service ───▶ MinIO
```

**RBAC dự kiến** — ánh xạ đúng nhu cầu thật của 4 consumer:

| Principal | Catalog role | Quyền |
|---|---|---|
| `spark_batch` | `hdos_writer` | Ghi `hdos_bronze`, `hdos_silver`, `hdos_gold` |
| `flink_cdc` | `bronze_writer` | Chỉ ghi `hdos_bronze` |
| `trino_reader` | `gold_reader` | **Chỉ đọc** `hdos_gold` (dbt + hdos-serving đi qua đây) |

Hiện tại cả 3 đều toàn quyền và có thể `DROP TABLE` bất cứ thứ gì.

---

## 4. Các bước

### Bước 1 — Nâng engine (làm TRƯỚC, độc lập với Polaris)

Làm riêng, merge riêng, verify riêng. **Đừng gộp với Polaris** — gộp vào là khi hỏng
không biết do cái nào.

```
Trino  435   → 479+          # docker-compose.yaml:267
Iceberg 1.5.2 → 1.7+         # docker/spark/Dockerfile:10,14 · docker/flink/Dockerfile:19
Flink  1.17  → 1.18+         # bắt buộc, do Iceberg
```

**Verify sau bước này (chưa đụng Polaris):**
- `make hdos-all` chạy trọn bronze → silver → gold.
- 63 dbt test còn xanh.
- Job CDC `tb_patient` submit lại được, snapshot 16.141 dòng, UPDATE vẫn chảy về.
- `/api/v1/dashboard/kpis` vẫn trả 7 card.

Nếu bước này gãy → **dừng, đừng đi tiếp**.

### Bước 2 — Dựng Polaris SONG SONG (chưa cutover)

Cả Polaris và `iceberg-rest` cùng muốn cổng 8181 → cho Polaris cổng khác (vd `8281`)
để **hai catalog sống cạnh nhau**. Đây là điều kiện để rollback được.

- Database riêng: `polaris_db`. **KHÔNG dùng lại `catalogdb`** — giữ nguyên nó làm
  đường lùi.
- `⚠️ Dùng tag có hậu tố `-incubating` (vd `apache/polaris:1.3.0-incubating`).
- Bootstrap **không idempotent** — chạy lần 2 sẽ lỗi. Nhớ khi viết script.

### Bước 3 — Tạo catalog + RBAC

Catalog payload (chế độ B), `allowedLocations` phải liệt kê **cả 2 bucket**:

```json
{
  "catalog": {
    "name": "hdos",
    "type": "INTERNAL",
    "properties": { "default-base-location": "s3://hdos-warehouse/" },
    "storageConfigInfo": {
      "storageType": "S3",
      "allowedLocations": ["s3://hdos-warehouse/", "s3://warehouse/"],
      "s3": {
        "endpoint": "http://minio:9000",
        "pathStyleAccess": true,
        "region": "us-east-1",
        "stsUnavailable": true
      }
    }
  }
}
```

> `stsUnavailable: true` đặt **trong `storageConfigInfo`**, KHÔNG dùng cờ server-level
> `SKIP_CREDENTIAL_SUBSCOPING_INDIRECTION` (cờ đó trả về storage config rỗng và fail;
> ở Polaris < 1.3.0 nó còn bị bỏ qua hoàn toàn).

Rồi tạo 3 principal + catalog role + grant theo bảng ở mục 3.

### Bước 4 — Chuyển dữ liệu: **REBUILD, đừng re-register**

Đây là điểm may mắn của dự án này. Toàn bộ Spark job đang là
`DROP TABLE ... PURGE` + `CREATE TABLE AS SELECT` (`hdos_common.py:49-52`), tức **full
refresh**. Nên không cần vật lộn re-register metadata.json vào Polaris:

- **Bronze/Silver/Gold**: trỏ Spark sang Polaris rồi chạy `make hdos-all`. Xong.
- **`patient_cdc`**: snapshot lại — đổi `CDC_CONN` sang tên mới, drop slot cũ, xoá topic,
  deploy lại. Quy trình đã có sẵn trong [`cdc-runbook.md`](cdc-runbook.md).

Chi phí: một lần chạy full (~5,6 triệu dòng JDBC) + snapshot lại 16k dòng CDC.

### Bước 5 — Đổi config từng engine, verify từng cái

**Spark** (`spark_session.py`):
```
spark.sql.catalog.iceberg.type          = rest
spark.sql.catalog.iceberg.uri           = http://polaris:8181/api/catalog
spark.sql.catalog.iceberg.warehouse     = hdos          # TÊN CATALOG, không phải s3://
spark.sql.catalog.iceberg.credential    = <client-id>:<client-secret>
spark.sql.catalog.iceberg.scope         = PRINCIPAL_ROLE:ALL
```

**Trino** (`query/trino/etc/catalog/iceberg.properties`):
```properties
connector.name=iceberg
iceberg.catalog.type=rest
iceberg.rest-catalog.uri=http://polaris:8181/api/catalog
iceberg.rest-catalog.warehouse=hdos
iceberg.rest-catalog.security=OAUTH2
iceberg.rest-catalog.oauth2.credential=<client-id>:<client-secret>
iceberg.rest-catalog.oauth2.scope=PRINCIPAL_ROLE:ALL
fs.native-s3.enabled=true
s3.endpoint=${ENV:MINIO_ENDPOINT}
s3.path-style-access=true
s3.aws-access-key=${ENV:TRINO_S3_KEY}        # user MinIO riêng, chỉ đọc gold
s3.aws-secret-key=${ENV:TRINO_S3_SECRET}
```

**Flink** (`cdc_common.py:_create_catalog`): đổi `'catalog-type'='rest'` sang URI Polaris
+ `credential` + `scope`.

Verify sau mỗi engine, đừng đổi cả 3 rồi mới test.

### Bước 6 — Cutover & rollback

`iceberg-rest` + `catalogdb` **vẫn còn nguyên**. Rollback = trỏ ngược
`ICEBERG_REST_URI` về `http://iceberg-rest:8181` và restart. Dữ liệu cũ còn nguyên vẹn
trong bucket.

Chỉ gỡ `iceberg-rest` khi Polaris đã chạy ổn định vài ngày.

### Bước 7 — Siết quyền MinIO (làm được NGAY, không cần chờ Polaris)

Tạo 3 user MinIO + policy, thay các key root trong compose. **Đây là việc có giá trị
bảo mật cao nhất trên mỗi giờ công bỏ ra** — nên cân nhắc làm nó TRƯỚC cả bước 1.

---

## 5. Rủi ro

| Rủi ro | Mức | Giảm thiểu |
|---|---|---|
| Nâng Flink làm hỏng job CDC vừa chạy được | **Cao** | Verify CDC end-to-end ở bước 1, trước khi đụng Polaris |
| Trino vending bug | Cao | Đi chế độ B, không dùng vending |
| Polaris đang incubating, API còn đổi | Trung bình | Pin tag `-incubating` cụ thể, đừng `:latest` |
| Nâng Trino làm vỡ dbt/serving | Trung bình | 63 dbt test làm lưới an toàn |
| Bootstrap chạy 2 lần → lỗi | Thấp | Script phải kiểm tra trước |

---

## 6. Nếu chỉ có 1 ngày thì làm gì

**Bước 7** (siết quyền MinIO theo service). Không cần Polaris, không cần nâng engine,
không rủi ro — mà xoá được đúng lỗ hổng lớn nhất: *mọi engine đang cầm root key của cả
object store chứa dữ liệu bệnh nhân*.

Polaris là đường đi đúng về lâu dài, nhưng nó là dự án **nhiều ngày** vì kéo theo nâng
cấp Trino + Iceberg + Flink — không phải một buổi chiều.

---

## Nguồn

- [Getting Started with Apache Polaris and MinIO](https://polaris.apache.org/guides/minio/) (chính thức)
- [Creating a catalog on S3-compatible storage](https://polaris.apache.org/releases/1.6.0/getting-started/creating-a-catalog/s3/catalog-ozone/) (`--no-sts`, `--path-style-access`)
- [Using Apache Polaris with FlashBlade](https://blog.everpuredata.com/purely-technical/using-apache-polaris-with-flashblade/) — `stsUnavailable`, Trino 454+/479+, tag `-incubating`
- [trinodb/trino#27416](https://github.com/trinodb/trino/issues/27416) — Trino không tôn trọng vended credentials
- [apache/polaris](https://github.com/apache/polaris)
