# Hướng dẫn INGEST dữ liệu vào HDOS (raw + silver)

Tài liệu đầy đủ để **bất kỳ ai** cũng ingest được dữ liệu vào hệ thống: từ khái
niệm, endpoint, các cách bơm dữ liệu (curl / Excel / mock), tới cách thêm bảng mới
và kiểm chứng.

---

## 1. Ingest hoạt động thế nào

Mỗi lần gọi API ingest, hệ thống làm **2 bước cho mọi bảng** (xem
`app/modules/ingest/router.py`):

```
POST /api/v1/ingest/<table>
        │
        ├─ 1) RAW   → ghi NDJSON (append-only) vào MinIO:
        │            s3://hdos-warehouse/hdos-raw/<table>/ingest_date=YYYY-MM-DD/<file>.json
        │            (audit/replay — mỗi lần gọi là 1 file mới, không đè)
        │
        └─ 2) SILVER → upsert Parquet vào Iceberg:
                     iceberg.hdos_silver.<table>  (query được ngay từ Trino)
```

- **Raw** giữ nguyên payload gốc (để truy vết / dựng lại). Append-only.
- **Silver** là bảng Iceberg CÓ KIỂU, **upsert theo khoá chính (PK)** — bắn lại
  cùng PK ⇒ ghi đè, không nhân đôi.
- Silver là **best-effort**: nếu silver lỗi (catalog down / bảng chưa khai spec)
  thì raw vẫn vào, request vẫn OK; xem trường `silver` trong response.

> **Quan trọng:** một bảng chỉ sang được silver khi đã khai **cả 2 chỗ**:
> pydantic model trong `ingest/schemas.py` **và** `TABLE_SPECS` trong
> `ingest/silver.py`. Thiếu `TABLE_SPECS` ⇒ silver trả `{"status":"skipped"}`,
> chỉ có raw. (Mục 6 hướng dẫn thêm bảng.)

---

## 2. Các endpoint

| Method | Đường dẫn | Việc |
|---|---|---|
| `GET`  | `/api/v1/ingest/tables` | Danh mục bảng hỗ trợ + trường bắt buộc |
| `POST` | `/api/v1/ingest/{table}` | Nhận 1 lô bản ghi → raw + silver |
| `GET`  | `/api/v1/ingest/{table}/batches` | Các lô raw đã nhận (mới nhất trước) |

**Body của POST** (một trong hai dạng):
```json
{ "rows": [ {...}, {...} ], "source": "ten-he-thong-gui" }
```
hoặc mảng trần: `[ {...}, {...} ]`

**Header:** `X-API-Key: <key>` — chỉ cần khi server bật env `INGEST_API_KEY`
(production nên bật; dev để trống thì endpoint mở).

**Response POST (200/201):**
```json
{
  "status": "ok", "table": "fact_kham_chua_benh",
  "rows": 50, "ingest_date": "2026-07-22",
  "path": "s3://hdos-warehouse/hdos-raw/.../....json",
  "silver": { "status": "ok", "table": "hdos_silver.fact_kham_chua_benh", "rows": 50 }
}
```

**Giới hạn:** tối đa `INGEST_MAX_ROWS` (mặc định 50.000) dòng/lô — lô lớn hơn phải chia nhỏ.

---

## 3. Ingest bằng curl (thủ công)

```bash
BASE=http://192.168.100.60:8000

# xem danh mục bảng + trường bắt buộc
curl -s "$BASE/api/v1/ingest/tables" | jq .

# bơm 1 dòng dimension
curl -X POST "$BASE/api/v1/ingest/dim_phong_ban" \
     -H 'Content-Type: application/json' \
     -d '{"rows":[{"ma_phong_ban":"PB01","ten_phong_ban":"Khoa Nội"}],"source":"his"}'

# bơm fact (mốc thời gian là chuỗi ISO-8601)
curl -X POST "$BASE/api/v1/ingest/fact_kham_chua_benh" \
     -H 'Content-Type: application/json' \
     -d '{"rows":[{
       "so_kham_benh_id":"SKB9001","benh_nhan_ma":"BN001","benh_nhan_ten":"Nguyễn Văn A",
       "ma_nhan_vien":"NV001","ma_phong_ban":"PB01","trang_thai_kham_id":1,
       "trang_thai_xn_id":null,"ma_tt_thanh_toan":1,"trang_thai_ylenh_thuoc":null,
       "is_ca_cap_cuu":false,"is_phan_cong_KCB":false,
       "time_dang_ky_kham":"2026-07-22T09:00:00","time_bat_dau_kham":null,
       "time_chi_dinh_cls":null,"time_lay_mau":null,"time_chay_may_xn":null,
       "time_tra_ket_qua_xn":null,"time_ra_ylenh":null,"time_thanh_toan":null,
       "time_xuat_thuoc":null,"time_hoan_thanh":null
     }]}'
```

---

## 4. Quy tắc dữ liệu (đọc kỹ khi gửi)

- **Validate all-or-nothing:** 1 dòng sai là **reject cả lô** (HTTP 422 kèm chi
  tiết dòng nào sai). Trường bắt buộc thiếu ⇒ reject; trường lạ vẫn được giữ ở raw
  (`extra="allow"`), silver bỏ qua.
- **Upsert theo PK:** mỗi bảng có 1 khoá tự nhiên (vd `so_kham_benh_id`,
  `ma_phong_ban`). Bắn lại cùng PK ⇒ **ghi đè**. Trong 1 lô trùng PK thì **bản
  cuối thắng**.
- **Kiểu dữ liệu khi gửi JSON:**
  - **Thời gian** (`time_*`, `ngay_tao`…): chuỗi **ISO-8601** `"YYYY-MM-DDTHH:MM:SS"`.
    (Excel/pandas: đổi datetime → ISO trước khi gửi.)
  - **Boolean** (`is_ca_cap_cuu`, `is_phan_cong_KCB`…): gửi `true/false`, hoặc
    `1/0`, hoặc `"Yes"/"No"` — server đều hiểu.
  - **Số nguyên/quyết định** (id, mã trạng thái): số hoặc chuỗi số đều được.
  - **Cột khai kiểu chuỗi** nhưng bạn có số (vd `trang_thai_ylenh_thuoc`): **ép sang
    chuỗi** trước khi gửi (`"0"`), nếu không sẽ 422.
  - **DECIMAL** (`so_ngay_dt`, `so_gio_su_dung`): gửi số thực; silver lưu float64.
- Silver `NULL`: gửi `null` (JSON) là được; với cột `X | None` thì **key phải có
  mặt**, giá trị `null`.

---

## 5. Ingest từ FILE EXCEL — cách nhanh nhất cho người khác

Dùng `tools/ingest_excel.py`: **mỗi SHEET = 1 bảng**, dòng đầu là header, các dòng
sau là bản ghi. Tự đổi datetime→ISO, tự ép kiểu cho khớp schema, gửi **dim trước
fact sau**, upsert theo PK.

```bash
cd kafka-flink/hdos-serving
pip install openpyxl              # nếu chưa có (đã cài sẵn trong .venv)

# xem trước, không gọi API
.venv/bin/python tools/ingest_excel.py --file ../data/seed_data_mart_kham_chua_benh.xlsx --dry-run

# bơm thật
.venv/bin/python tools/ingest_excel.py \
    --file ../data/seed_data_mart_kham_chua_benh.xlsx \
    --base-url http://192.168.100.60:8000
```

Yêu cầu file Excel:
- Tên mỗi sheet **trùng tên bảng** hợp lệ (`dim_phong_ban`, `fact_kham_chua_benh`…).
  Sheet lạ sẽ bị bỏ qua (báo).
- Dòng 1 = tên cột (khớp trường của bảng). Cột thừa được giữ ở raw, silver bỏ qua.
- Chạy lại cùng file ⇒ upsert đè (không nhân đôi).

---

## 6. Sinh dữ liệu MOCK (khi chưa có nguồn thật)

| Tool | Sinh gì |
|---|---|
| `make seed-reset` (`tools/seed_reset.py`) | **Cả 56 bảng** (39 dim + 17 fact, M01→M04 · M06 · M07 · M10) từ `seed/*.csv` |
| `tools/seed_build.py` | Sinh lại chính bộ `seed/*.csv` đó |
| `tools/simulator.py` | Giả "đang chạy" realtime cho hàng đợi khám hôm nay |

```bash
make seed-reset-dry     # xem trước sẽ xoá/nạp gì
make seed-reset         # XOÁ SẠCH raw + silver rồi nạp lại
```

Bộ seed là dữ liệu **cố định**: hai lần chạy ra cùng kết quả, và mốc thời gian tự
dịch để ngày neo = hôm nay (nếu không thì hôm sau mọi màn hình lọc `current_date`
sẽ trống trơn).

Các script sinh mock rời trước đây (`mockdata.py`, `mockdata_noitru.py`,
`seed_kcb_50.py`, `seed_noitru.py`, `seed_emergency_unassigned.py`,
`mockgen_m04.py`) **đã bị gỡ bỏ**: mỗi cái sinh một bộ khác nhau nên chạy lẫn là
khoá ngoại không khớp giữa các module, và không lần nào tái hiện lại được y hệt.

---

## 7. Thêm BẢNG MỚI vào ingest

Để một bảng mới đi được **cả raw + silver**, khai **2 chỗ**:

### B1. `app/modules/ingest/schemas.py` — pydantic model + đăng ký

```python
class DimViDu(RawDim):                 # RawDim = base, extra="allow"
    ma_vi_du: str | int                # trường bắt buộc (thiếu là reject)
    ten_vi_du: str

# đăng ký vào registry:
DIM_TABLES  = { ..., "dim_vi_du": DimViDu }      # hoặc FACT_TABLES
```
Quy ước kiểu để lenient: mã dùng `str | int`, thời gian `str`/`str | None`, cờ
`bool | int`, số thực `float | int | str | None`. `... | None` = "thiếu key thì
reject, gửi null thì nhận".

### B2. `app/modules/ingest/silver.py` — TABLE_SPECS (pyarrow + converter)

```python
TABLE_SPECS = {
    ...,
    "dim_vi_du": {
        "key": "ma_vi_du",                       # khoá upsert (PK)
        "cols": [
            ("ma_vi_du", pa.string(), _str),
            ("ten_vi_du", pa.string(), _str),
        ],
    },
}
```

**Bảng kiểu Iceberg ⇄ pyarrow ⇄ converter:**

| Kiểu nghiệp vụ | pyarrow | converter |
|---|---|---|
| chuỗi (nvarchar) | `pa.string()` | `_str` |
| INT | `pa.int32()` | `_int` |
| BIGINT | `pa.int64()` | `_int` |
| BIT / boolean | `pa.bool_()` | `_bool` |
| DATE | `pa.date32()` | `_date` |
| DATETIME (ISO) | `pa.timestamp("us")` | `_ts` |
| DECIMAL / số thực | `pa.float64()` | `_float` |

> Chỉ khai cột cần dùng; cột thừa trong payload sẽ bị silver bỏ qua. Cột khai ở
> spec mà lô cũ chưa gửi ⇒ `None` (NULL), không lỗi.

Xong 2 bước là **KHÔNG cần sửa gì thêm** — endpoint `/api/v1/ingest/dim_vi_du`
tự có, `/api/v1/ingest/tables` tự liệt kê. **Rebuild container** (`make hdos-up`)
để server nạp bảng mới.

### B3 (chỉ khi THÊM CỘT vào bảng ĐÃ CÓ dữ liệu)

Không cần làm gì thêm: `_evolve_schema` (`ingest/silver.py`) so `TABLE_SPECS` với
schema thật của bảng Iceberg ở mỗi lần ingest, thiếu cột nào thì `ALTER` bổ sung
trong lần POST đầu tiên sau khi rebuild. Iceberg thêm cột là thao tác metadata —
không viết lại file cũ, dòng cũ đọc ra `NULL`.

> Trước khi có bước này, cột mới khai trong `TABLE_SPECS` mà bảng chưa có sẽ bị
> **bỏ qua lặng lẽ** (`_build_arrow` lặp theo schema thật của bảng): ingest vẫn
> báo `silver: ok`, Trino vẫn không thấy cột. Nếu tự tiến hoá thất bại, response
> `silver.status = "error"` kèm sẵn câu `ALTER TABLE ... ADD COLUMN ...` để chạy
> tay trên Trino.

Chỉ THÊM cột là tự động. **Đổi kiểu** hay **xoá cột** phải làm tay và cân nhắc —
cả hai đều có thể làm hỏng query đang chạy.

Cột thêm sau nên khai **tuỳ chọn** (`| None = None`) trong pydantic model, nếu
không mọi bên gửi chưa cập nhật sẽ 422 ngay lần bắn kế tiếp.

---

## 8. Kiểm chứng dữ liệu

**Từ response ingest:** `silver.status == "ok"` là đã vào silver.

**Từ Trino:**
```sql
SELECT count(*) FROM iceberg.hdos_silver.fact_kham_chua_benh;
SELECT * FROM iceberg.hdos_silver.dim_phong_ban LIMIT 10;
SHOW TABLES FROM iceberg.hdos_silver;
```

**Từ raw (đối soát lô):**
```bash
curl -s "$BASE/api/v1/ingest/fact_kham_chua_benh/batches?limit=5" | jq .
```

---

## 9. Xoá / reset dữ liệu (làm sạch trước khi seed lại)

Silver là Iceberg nên xoá bằng SQL trên Trino:
```sql
DELETE FROM iceberg.hdos_silver.fact_kham_chua_benh;         -- xoá toàn bộ 1 bảng
DELETE FROM iceberg.hdos_silver.fact_kham_chua_benh WHERE so_kham_benh_id LIKE 'SIM-%';  -- xoá 1 nhóm
DROP TABLE iceberg.hdos_silver.<table>;                      -- bỏ hẳn bảng
```
> `DROP TABLE` gỡ bảng khỏi catalog VÀ xoá file trên MinIO; `DELETE` chỉ xoá dòng.

**Raw** là append-only: bắn lại là thêm file mới, nên nó phình dần trong khi silver
chỉ giữ bản mới nhất của mỗi khoá.

Muốn dọn sạch cả hai tầng cùng lúc thì dùng `make seed-reset` — nó xoá 56 bảng ở
**cả raw lẫn silver** rồi nạp lại bộ CSV. Giữ nhật ký raw thì thêm `--keep-raw`.
Xoá tay một bảng: xoá prefix `s3://hdos-warehouse/hdos-raw/<table>/`.

---

## 10. Cấu hình (biến môi trường)

| ENV | Mặc định | Ý nghĩa |
|---|---|---|
| `INGEST_API_KEY` | (trống) | Bật thì POST cần header `X-API-Key` |
| `INGEST_MAX_ROWS` | `50000` | Trần số dòng mỗi lô |
| `INGEST_SILVER_ENABLED` | `1` | `0` = chỉ ghi raw, bỏ silver |
| `MINIO_BUCKET_HDOS` | `hdos-warehouse` | Bucket raw + silver |
| `MINIO_ENDPOINT` | `http://minio:9000` | Endpoint MinIO (nội bộ docker) |
| `ICEBERG_REST_URI` | `http://iceberg-rest:8181` | Catalog Iceberg REST |
| `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` | `minio` / `minio123` | Khoá MinIO |

---

## 11. Các bảng ingest hỗ trợ (hiện tại)

**Khám chữa bệnh (7):** `dim_phong_ban` · `dim_benh_nhan` · `dim_nhan_vien` ·
`dim_trang_thai_xn` · `dim_tt_thanh_toan` · `dim_trang_thai_kham` ·
`fact_kham_chua_benh`

**Nội trú & giường (7):** `dim_giuong_benh` · `dim_date` ·
`dim_loai_su_kien_giuong` · `dim_trang_thai_dt` · `fact_dieu_tri` ·
`fact_giuong_thay_doi` · `fact_giuong_hang_ngay_snapshot`

Danh mục cập nhật realtime: `GET /api/v1/ingest/tables`.
