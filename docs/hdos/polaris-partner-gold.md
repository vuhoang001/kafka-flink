# Gold từ Polaris của partner — tài liệu & cách tự kiểm chứng

Ngày làm: **2026-07-13** · Commit: `510ef62`

Từ nay `hdos-serving` đọc **gold của partner** qua Apache Polaris, thay vì gold local.
Bronze/CDC vẫn ở catalog local. Tài liệu này ghi lại **cái gì đã đổi, vì sao, và làm sao
kiểm chứng lại** — từng tầng một, để lần sau hỏng thì biết hỏng ở đâu.

---

## 1. Kiến trúc

```
                        ┌──────────────────────────────────────────┐
  hdos-serving ────────▶│  TRINO (192.168.100.60:8080)             │
  dbt / Superset        │                                          │
                        │  catalog `polaris`  ─── gold             │
                        │  catalog `iceberg`  ─── bronze/silver/CDC│
                        └───────┬──────────────────────┬───────────┘
                                │                      │
          control plane ────────┤                      ├──── control plane
          (hỏi bảng ở đâu)      │                      │     (local)
                                ▼                      ▼
                   Polaris .66:8181/api/catalog   iceberg-rest:8181
                   warehouse = gold_catalog        + Postgres catalogdb
                   namespace = hdos_dw (35 bảng)
                                │                      │
          data plane ───────────┤                      ├──── data plane
          (đọc parquet)         ▼                      ▼
                   MinIO .66:9001                 MinIO .60:9000
                   bucket s3://gold/              warehouse + hdos-warehouse
```

**Điểm mấu chốt:** Trino chạy **hai catalog song song**. Không phải thay thế — vì
partner **chỉ có gold**, không có bronze. Card "Tổng bệnh nhân" trên dashboard vẫn phải
đọc `iceberg.hdos_bronze.patient_cdc` của mình.

---

## 2. Thông tin kết nối

| | |
|---|---|
| Polaris REST | `http://192.168.100.66:8181/api/catalog` |
| Warehouse (tên catalog trong Polaris) | `gold_catalog` |
| Namespace | `hdos_dw` — **35 bảng** |
| OAuth2 credential | xem `POLARIS_CREDENTIAL` trong `.env` |
| MinIO partner (data plane) | `http://192.168.100.66:9001`, xem `POLARIS_S3_KEY` / `POLARIS_S3_SECRET` trong `.env` |
| Bucket dữ liệu | `s3://gold/rest/hdos_dw/<table>/` |

Tất cả nằm trong `.env` (gitignored). `.env.example` chỉ có placeholder.

---

## 3. File đã đổi

| File | Đổi gì |
|---|---|
| `query/trino/etc/catalog/polaris.properties` | **MỚI** — catalog Trino thứ 2 |
| `docker-compose.yaml` | Truyền 7 biến `POLARIS_*` vào service `trino`; thêm `TRINO_CATALOG` / `HDOS_GOLD_SCHEMA` cho `hdos-serving` |
| `hdos-serving/app/shared/trino_client.py` | Default catalog `iceberg`→`polaris`, schema `hdos_gold`→`hdos_dw` |
| `hdos-serving/app/shared/gold.py` | `GOLD` không còn hardcode, đọc từ env |
| `.env` / `.env.example` | Thêm `POLARIS_*` |

**Không sửa một câu SQL nào** — vì 7/7 bảng API dùng đều khớp cột với gold local.

---

## 4. ⚠️ Ba quyết định kỹ thuật (đọc trước khi sửa gì)

### 4.1 Credential vending KHÔNG dùng được — Trino phải cầm static key

Đã kiểm chứng: gửi header `X-Iceberg-Access-Delegation: vended-credentials` →
Polaris trả **400**:

```
Credential vending was requested for table hdos_dw.dim_department,
but no credentials are available
```

Polaris **chỉ vend** `s3.endpoint`, `s3.path-style-access`, `client.region` — **không vend
key**. Nên `polaris.properties` bắt buộc có `s3.aws-access-key` / `s3.aws-secret-key`.

→ **Đừng cố bật vending**, nó sẽ fail. Nếu partner sau này bật STS thì mới xét lại.

### 4.2 KHÔNG khai `iceberg.rest-catalog.oauth2.scope`

Property này **chỉ có từ Trino 454**. Ta đang chạy **Trino 435**
(`docker-compose.yaml`). Khai vào là Trino báo property lạ và **không khởi động**.

Đã test: Polaris của partner chấp nhận **cả** scope mặc định (`catalog`) **lẫn**
`PRINCIPAL_ROLE:ALL` → bỏ hẳn dòng đó là an toàn.

### 4.3 Dùng `fs.native-s3`, KHÔNG dùng `hive.s3.*`

Partner đưa config kiểu `hive.s3.*` (legacy). Catalog `iceberg` local đang dùng
`fs.native-s3.enabled=true` + `s3.*` và chạy tốt trên Trino 435.

→ Dùng thống nhất kiểu native. **Đừng trộn 2 kiểu trong 1 file** — Trino sẽ báo lỗi
property lạ và không start.

---

## 5. Bằng chứng đã kiểm chứng (2026-07-13)

Rủi ro lớn nhất: **file catalog sai → Trino không khởi động → sập cả dbt lẫn serving.**
Nên đã test bằng **container Trino 435 riêng**, không đụng production:

| Kiểm tra | Kết quả |
|---|---|
| Trino 435 khởi động với `polaris.properties` | ✅ lên bình thường |
| `SHOW SCHEMAS FROM polaris` | ✅ `hdos_dw` |
| `SHOW TABLES FROM polaris.hdos_dw` | ✅ **35 bảng** |
| Đọc data plane (parquet từ MinIO .66) | ✅ `mart_patient_flow_daily` ra số |
| 7 bảng API dùng — khớp cột? | ✅ **7/7 khớp**, không phải sửa SQL |
| Số dòng vs gold local | ✅ khớp: 149 / 115 / 7 / 19 / 16 / 58810 / 37 |
| Toàn bộ endpoint dashboard + M01 + M02 | ✅ trả số thật từ partner |

Số liệu đọc được từ partner: **BOR 71%**, **546/769 giường**, **LOS 3.5 ngày**, 13 khoa
nội trú, 19 khoa doanh thu.

---

## 6. Deploy (trên `.60`)

```bash
cd ~/kafka-flink
git pull
```

**`.env` bị gitignore → phải thêm tay:**

```bash
cat >> .env <<'EOF'
POLARIS_URI=http://192.168.100.66:8181/api/catalog
POLARIS_WAREHOUSE=gold_catalog
POLARIS_CREDENTIAL=<client_id>:<client_secret>      # partner cấp
POLARIS_S3_ENDPOINT=http://192.168.100.66:9001
POLARIS_S3_REGION=us-east-1
POLARIS_S3_KEY=<access_key>                         # partner cấp
POLARIS_S3_SECRET=<secret_key>
TRINO_CATALOG=polaris
HDOS_GOLD_SCHEMA=hdos_dw
EOF
```

Trino **chỉ nạp catalog lúc khởi động** → bắt buộc recreate:

```bash
docker compose up -d --force-recreate trino hdos-serving
```

---

## 7. Cách tự kiểm chứng — soi từng tầng

Chạy lần lượt. Tầng nào fail thì lỗi nằm ở đúng tầng đó.

### Tầng 1 — Mạng: `.60` có tới được partner không?

```bash
docker exec trino bash -c 'timeout 5 bash -c "</dev/tcp/192.168.100.66/8181" && echo "Polaris OK" || echo "Polaris BLOCKED"'
docker exec trino bash -c 'timeout 5 bash -c "</dev/tcp/192.168.100.66/9001" && echo "MinIO OK"   || echo "MinIO BLOCKED"'
```

Fail → firewall / partner đổi IP. Mọi thứ dưới sẽ fail theo.

### Tầng 2 — OAuth2: credential còn sống không?

```bash
source .env
curl -s -X POST "$POLARIS_URI/v1/oauth/tokens" \
  -d grant_type=client_credentials \
  -d client_id="${POLARIS_CREDENTIAL%%:*}" \
  -d client_secret="${POLARIS_CREDENTIAL##*:}" \
  -d scope=PRINCIPAL_ROLE:ALL
```

Kỳ vọng: JSON có `access_token`. Ra `401` → partner đã đổi/thu hồi credential.

### Tầng 3 — Control plane: Trino thấy catalog chưa?

```bash
docker exec trino trino --execute "SHOW CATALOGS"                  # phải có 'polaris'
docker exec trino trino --execute "SHOW SCHEMAS FROM polaris"      # phải có 'hdos_dw'
docker exec trino trino --execute "SHOW TABLES FROM polaris.hdos_dw" | wc -l   # 35
```

`SHOW CATALOGS` không có `polaris` → **Trino chưa restart** hoặc catalog file lỗi:

```bash
docker logs trino 2>&1 | grep -iE 'polaris|error|unknown property' | head
```

### Tầng 4 — Data plane: đọc được parquet không?

```bash
docker exec trino trino --execute \
  "SELECT date_key, so_luot_kham FROM polaris.hdos_dw.mart_patient_flow_daily ORDER BY date_key DESC LIMIT 3"
```

Tầng 3 OK mà tầng 4 fail (`Access Denied` / `403`) → **sai key MinIO** hoặc sai
`POLARIS_S3_ENDPOINT`. Nhớ: control plane và data plane là **2 đường độc lập**, catalog
chạy không có nghĩa là đọc được dữ liệu.

### Tầng 5 — API

```bash
curl -s http://localhost:8000/api/v1/dashboard/kpis | python3 -m json.tool
```

Kỳ vọng **7 card**, trong đó `BOR toàn viện` ≈ 71%, `Tổng bệnh nhân` ≈ 16k.

- Chỉ có **6 card** (thiếu "Tổng bệnh nhân") → catalog `iceberg` local có vấn đề
  (card đó đọc `iceberg.hdos_bronze.patient_cdc`, KHÔNG phải từ partner).
- Card gold về giá trị mock (BOR 87%) → API không đọc được `polaris` → quay lại tầng 3/4.

---

## 8. Rollback về gold local

Không cần sửa code, chỉ đổi 2 biến env trên `.60`:

```bash
sed -i 's/^TRINO_CATALOG=.*/TRINO_CATALOG=iceberg/'      .env
sed -i 's/^HDOS_GOLD_SCHEMA=.*/HDOS_GOLD_SCHEMA=hdos_gold/' .env
docker compose up -d --force-recreate hdos-serving
```

Gold local (`iceberg.hdos_gold`) **vẫn còn nguyên**, chưa xoá gì. Catalog `polaris` để
đó cũng vô hại.

---

## 9. Những gì KHÔNG đổi

- **Pipeline batch** (`make hdos-all`) vẫn ghi vào gold **local**. Partner gold là
  **chỉ đọc** với ta.
- **CDC** `tb_patient` vẫn chạy vào `iceberg.hdos_bronze.patient_cdc` local.
- **dbt** vẫn test trên gold local (`profiles.yml` chưa đổi). Nếu muốn dbt test gold của
  partner thì phải sửa riêng — **chưa làm**.

→ Hệ quả: gold local và gold partner giờ là **2 bản độc lập**, có thể lệch nhau theo
thời gian. API đọc partner, dbt test local. Cần thống nhất thì phải quyết định riêng.

---

## 10. Rủi ro còn tồn

| Rủi ro | Ghi chú |
|---|---|
| Credential partner hết hạn / bị thu hồi | API rơi về mock (không sập). Kiểm tra tầng 2. |
| Partner đổi schema `hdos_dw` | 7 bảng API dùng phải giữ nguyên cột — xem mục 5 |
| Key MinIO partner là **key admin** | Ta đang cầm quyền admin trên object store của partner. Nên xin key read-only. |
| Gold local vs gold partner lệch nhau | Xem mục 9 |
