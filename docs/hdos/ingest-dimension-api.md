# Ingest API — bên thứ ba bắn Dimension sang raw zone

Bên thứ ba **push** dữ liệu 6 bảng dimension qua HTTP; mỗi lần gọi API là **một
file mới** trong `s3://hdos-warehouse/hdos-raw/<ten_bang>/`. Không có job kéo
(pull), không đè dữ liệu cũ.

Code: `hdos-serving/app/modules/ingest/` (`schemas.py` · `storage.py` · `router.py`)

## Luồng

```
Bên thứ ba ──POST /api/v1/ingest/<dim>──> hdos-serving ──> MinIO
                                                            s3://hdos-warehouse/hdos-raw/
                                                              <ten_bang>/ingest_date=YYYY-MM-DD/
                                                                <ten_bang>_<ts>_<batch>.json
```

Đây mới là **raw zone** — dữ liệu thô, append-only. Spark đọc lên để làm Bronze/
Silver/Gold là bước sau, không nằm trong phạm vi API này.

## 6 bảng nhận được

| Bảng | Trường bắt buộc |
|---|---|
| `dim_phong_ban` | `ma_phong_ban`, `ten_phong_ban` |
| `dim_benh_nhan` | `ma_benh_nhan`, `ten_benh_nhan` |
| `dim_nhan_vien` | `ma_nhan_vien`, `ten_nhan_vien`, `vai_tro` |
| `dim_trang_thai_xn` | `trang_thai_xn_id`, `trang_thai_xn_desc` |
| `dim_tt_thanh_toan` | `ma_tt_thanh_toan`, `ma_thanh_toan_decs` |
| `dim_trang_thai_kham` | `trang_thai_kham_id`, `trang_thai_kham_desc` |

> `ma_thanh_toan_decs` giữ đúng chính tả trong file spec (khả năng cao là typo của
> `desc`). Nếu muốn đổi thì sửa ở Silver, đừng sửa ở raw — raw phải khớp cái bên
> gửi thực sự gửi.

Bên thứ ba tự tra danh mục này qua `GET /api/v1/ingest/tables`.

## Gọi API

```bash
curl -X POST http://<host>:8000/api/v1/ingest/dim_phong_ban \
  -H 'Content-Type: application/json' \
  -H 'X-API-Key: <INGEST_API_KEY>' \
  -d '{
        "source": "partner-x",
        "rows": [
          {"ma_phong_ban": "PB01", "ten_phong_ban": "Khoa Nội"},
          {"ma_phong_ban": "PB02", "ten_phong_ban": "Khoa Ngoại"}
        ]
      }'
```

Trả về `201`:

```json
{"status":"ok","table":"dim_phong_ban","batch_id":"b3a20bbd","rows":2,
 "ingest_date":"2026-07-20","ingested_at":"2026-07-20T01:18:43.682968+00:00",
 "path":"s3://hdos-warehouse/hdos-raw/dim_phong_ban/ingest_date=2026-07-20/dim_phong_ban_20260720T011843_b3a20bbd.json",
 "bytes":315}
```

Body dạng **mảng trần** cũng chấp nhận (`[{...},{...}]`) cho bên nào gửi kiểu đó —
lúc đó không có `source`.

### Endpoint

| Method | Path | Việc |
|---|---|---|
| `GET` | `/api/v1/ingest/tables` | Danh mục bảng + trường bắt buộc |
| `POST` | `/api/v1/ingest/{table}` | Nhận một lô → ghi 1 file raw |
| `GET` | `/api/v1/ingest/{table}/batches` | Các lô đã nhận (mới nhất trước), để đối soát |

### Mã lỗi

| Code | Nghĩa |
|---|---|
| `401` | Sai/thiếu `X-API-Key` |
| `404` | Tên bảng không nằm trong 6 bảng trên |
| `413` | Lô vượt `INGEST_MAX_ROWS` (mặc định 50 000 dòng) — chia nhỏ ra |
| `422` | Có dòng thiếu trường bắt buộc (trả về tối đa 10 dòng lỗi đầu) |
| `502` | Ghi MinIO thất bại (MinIO chết / sai credential / thiếu bucket) |

## Quy ước ghi

- **Append-only.** Tên file có timestamp + batch id ngẫu nhiên nên không bao giờ
  đè lên nhau. Gọi lại cùng dữ liệu = tạo file thứ hai, KHÔNG dedup — chống trùng
  là việc của Silver.
- **All-or-nothing.** Một dòng sai là reject cả lô, để file raw không lẫn bản ghi hỏng.
- **Giữ trường thừa.** Bên gửi kèm cột lạ thì vẫn ghi xuống, không cắt.
- **NDJSON**, mỗi dòng một record, đọc thẳng bằng Spark:

  ```python
  spark.read.json("s3a://hdos-warehouse/hdos-raw/dim_phong_ban/")
  ```

  `ingest_date` là cột partition Spark tự nhận (ngày **NHẬN**, không phải ngày
  nghiệp vụ).
- Mỗi dòng được gắn thêm `_ingested_at`, `_batch_id`, `_source` để truy vết lô nào,
  lúc nào, ai bắn.

## Cấu hình

Trong `.env`:

```bash
MINIO_BUCKET_HDOS=hdos-warehouse
HDOS_RAW_PREFIX=hdos-raw
INGEST_API_KEY=            # ⚠️ ĐỂ TRỐNG = ai cũng ghi được. Production PHẢI set.
```

`INGEST_API_KEY` trống thì endpoint ghi mở toang (tiện dev/local). Trước khi đưa
cho bên thứ ba, set key và gửi riêng cho họ.

`INGEST_MAX_ROWS` (mặc định `50000`) chặn lô quá to làm file raw không đọc nổi.

## Đã kiểm chứng

Test end-to-end với MinIO thật (container tạm), tất cả pass:

- ghi hợp lệ → `201`, file xuất hiện đúng đường dẫn, tiếng Việt không lỗi font
- gọi lần 2 → file thứ hai, file cũ nguyên vẹn (append-only)
- sai API key → `401` · bảng lạ → `404` · thiếu `vai_tro` → `422` kèm tên trường
- body mảng trần + trường thừa `ghi_chu` → `201`, trường thừa được giữ lại
