---
marp: true
theme: default
paginate: true
size: 16:9
---

# HDOS

## Dữ liệu đi từ bệnh viện lên dashboard bằng đường nào

Cập nhật **05/08/2026** — bản này mô tả hệ thống **sau lần thu gọn 27/07/2026**.

Bản đồ chi tiết kèm hình Mermaid: `docs/hdos/KIEN-TRUC-TONG-QUAN.md`
Kiến trúc cũ (Spark · Kafka · Flink · Airflow): xem slide cuối.

---

## Một câu tóm tắt

HDOS hôm nay là **một luồng thẳng, không có bộ điều phối**.

Bên thứ ba POST dữ liệu vào `hdos-serving`. API ghi song song hai nơi —
NDJSON thô để đối soát, bảng Iceberg có kiểu để query.
Cũng chính API đó đọc ngược qua Trino và trả JSON cho dashboard.

Toàn bộ kho dữ liệu nằm ở **máy khác**.
Stack chạy hằng ngày **không giữ trạng thái nào**.

---

## Bức tranh tổng thể

```
  Bên thứ ba (HIS) · tools/simulator.py
              │  POST /api/v1/ingest/<table>   (lô ≤ 50.000 dòng)
              ▼
     hdos-serving (FastAPI)  ── validate ALL-OR-NOTHING (Pydantic)
              │
      ┌───────┴────────┐
      │ boto3          │ PyIceberg
      ▼                ▼
  RAW · NDJSON     SILVER · Iceberg/Parquet
  append-only      upsert theo khoá chính
      │                │
      └──────► MÁY .66 ◄──────  MinIO (file) + Polaris (catalog)
                  │             + gold của partner: hdos_dw, CHỈ ĐỌC
                  ▼
                Trino ──► hdos-serving (cache) ──► front-end hdos-v3
```

---

## Đường ghi — bốn bước, không hơn

**1. Nhận** `POST /api/v1/ingest/<table>`, header `X-API-Key`, lô ≤ 50.000 dòng.

**2. Validate cả lô** bằng Pydantic. Sai một dòng → **422 cho cả lô**.
Không nhận một nửa: nửa vời khó đối soát hơn là từ chối thẳng.

**3a. RAW** → `hdos-raw/<table>/ingest_date=YYYY-MM-DD/*.json`, NDJSON, **chỉ nối thêm**.
Đây là nguồn sự thật để phát lại. `hdos-raw-seed/` là prefix riêng cho dữ liệu mock.

**3b. SILVER** → `hdos_silver.<table>`, Parquet có kiểu, **upsert theo khoá chính**.

Hai đích ghi song song, cùng một payload, hai mục đích khác nhau:
raw để **đối soát**, silver để **query**.

---

## Đường đọc — chín chặng

```
[4] Trino          engine SQL duy nhất · 3 catalog
[5] repository.py  chỉ SQL, trả list[dict] — nguồn khai ở app/core/sources.py
[6] service.py     business logic, dựng card, quyết định fallback
[7] router.py      route + response_model → hợp đồng với FE
[8] front-end      api (Zod) → service (đổi tên trường) → hook (React Query) → component
[9] màn hình       ví dụ M01 "Điều hành Khám chữa bệnh"
```

Hai quy tắc bao trùm:

**Luồng một chiều** — không chặng nào gọi ngược lên chặng trước.
**Mỗi chặng một việc** — SQL chỉ ở repository, logic chỉ ở service, HTTP chỉ ở router.

Đổi nguồn dữ liệu = đổi ENV, **không sửa SQL** (nhờ `Source` trong `sources.py`).

---

## Ba tầng số liệu — và thứ tự rơi

Card **không báo lỗi** khi tầng trên trống. Nó **rơi xuống tầng dưới**.

| Ưu tiên | Nguồn | Ghi chú |
|---|---|---|
| 1 | `hdos_silver` — silver của ta | do ingest của ta ghi; có gì thật thì lấy ở đây |
| 2 | `polaris.hdos_dw` · `polaris_silver.hdos_dm` | mart partner, số tổng hợp sẵn, ta **chỉ đọc** |
| 3 | mock trong `service/data.py` | hằng số; màn hình không bao giờ trắng |

**Hệ quả phải nói thẳng:** *số vẫn hiện* ≠ *dữ liệu thật đã vào*.

Xoá sạch silver mà dashboard vẫn có số là **chuyện bình thường**.
Muốn biết card đang ăn tầng nào thì soi thẳng bằng Trino, đừng tin màn hình.

---

## Ba máy, ba vai

```
192.168.100.60 — CHẠY APP, KHÔNG GIỮ DỮ LIỆU
  hdos-fe (nginx) :333 · hdos-serving :8000 · trino :8080 · hdos-redis (không mở cổng)
  không container nào có volume → `docker compose down -v` vô hại
  ⚠️ máy DÙNG CHUNG nhiều dự án — không bao giờ `docker prune`

192.168.100.66 — KHO
  MinIO (mọi file Parquet + NDJSON) · Polaris (catalog Iceberg) · gold của partner

192.168.100.55 — NGOÀI ĐƯỜNG DỮ LIỆU
  System Service :3014 — tài khoản, phân quyền; FE proxy qua /system-api
```

Mọi thứ đáng giá đều nằm ở `.66`. Máy `.60` hỏng thì dựng lại; `.66` mất là mất thật.

---

## Từng thành phần — mất nó thì sao

| Thành phần | Vai trò | Mất nó thì sao |
|---|---|---|
| `hdos-serving` | FastAPI, vừa nhận ingest vừa phục vụ dashboard, 23 router | đứng cả hệ thống |
| Trino | engine SQL duy nhất | dashboard chết, ingest vẫn ghi bình thường |
| Polaris `.66` | catalog Iceberg — sổ sách bảng/snapshot/file | còn file, **mất bảng** |
| MinIO `.66` | raw NDJSON + toàn bộ Parquet | mất dữ liệu thật — không dựng lại được |
| Redis | cache L2 chung cho 8 worker | chỉ chậm hơn, app tự rơi về cache tiến trình |
| `hdos-v3` | 24 feature, mỗi màn một feature khép kín | không ai xem được số, API vẫn gọi qua `/docs` |

---

## Đường đọc chậm ở đâu — và đã vá thế nào

**Vấn đề:** 8 worker × cache theo tiến trình = một câu SQL chạy tới 8 lần mỗi TTL.
Đo thật: 12 lần gọi cùng endpoint → 9 câu Trino thay vì 3.

**Vá:** thêm **cache L2 trên Redis** dùng chung cho mọi worker, khoá là **nguyên văn câu SQL**.
Redis hỏng → app tự rơi về L1, không sập (cố ý **không** `depends_on: service_healthy`).

**Đo nghẽn ở đâu:** REST `/v1/query` của Trino cho `elapsed` và `queued`.
`queued` cỡ micro-giây mà API vẫn chậm → lỗi nằm ở serving, không phải Trino.

---

## Bốn cái bẫy của kiến trúc này

**1. Bơm xong, số chưa đổi ngay** — TTL 60s là đánh đổi có chủ ý.
Kiểm chứng thì đặt `HDOS_QUERY_CACHE_TTL=0`.

**2. Mỗi lần POST đẻ một snapshot** — bảng vụn thành hàng trăm file nhỏ, API chậm dần thấy rõ.
Đã đo: 392 file / 3,6 MB. Có cron gộp file **02:00** hằng đêm.

**3. Máy chạy UTC, phiên Trino giờ VN** — lệch **420 phút** làm mọi "phút chờ", TAT,
thời gian nằm viện sai hết. Dấu hiệu: dòng seed và dòng vừa bơm cho kết quả khác kiểu nhau.

**4. Container healthy ≠ code mới đã chạy** — `.60` từng tụt hậu **33 file** so với repo
mà vẫn xanh hết. Muốn chắc thì so md5 cả cây file.

---

## Lịch sử: kiến trúc trước 27/07/2026

Repo này **từng là** một data platform Medallion đầy đủ:

| Đã gỡ | Từng làm gì |
|---|---|
| **Spark 3.5.1** | batch JDBC từ HIS Postgres → bronze → silver → gold, full-reload |
| **Debezium → Kafka → Flink** | CDC realtime `tb_patient`, độ trễ đo thật ~15 giây |
| **Airflow 2.9.3** | DAG `hdos_medallion` `@daily` + bảo trì Iceberg 02:00 |
| **dbt** | test dữ liệu |
| **MinIO · iceberg-rest · Postgres** cục bộ | kho + catalog chạy tại chỗ |
| **tầng bronze** | bản sao thô 20 bảng |

Lịch sử git còn nguyên. Tài liệu CDC/pipeline còn trong `docs/` để tra cứu,
nhưng **không còn code tương ứng trong repo**.

---

## Bài học từ bản cũ vẫn còn giá trị

**Snapshot chạy được không chứng minh CDC chạy được** — `REPLICA IDENTITY FULL` thiếu thì
UPDATE đầu tiên mới giết job. Nguyên tắc chung: *đường hạnh phúc chạy được không chứng minh
đường thật chạy được.*

**Replication slot có thể giết DB bệnh viện** — WAL giữ vô hạn, consumer chết là đầy disk.
Nguyên tắc chung: *mọi thứ giữ hộ dữ liệu đều cần một cái van.*

**Không bao giờ `SELECT *`** — PII bị chặn **tại nguồn**, ở tầng projection cột.
Dữ liệu nhạy cảm không rời khỏi HIS thì không cần bảo vệ nó ở lakehouse.

---

## Tóm lại

**Đơn giản hơn nhiều so với bản cũ** — một API nhận dữ liệu trực tiếp, thay cho
Spark + Kafka + Flink + Airflow.

**Đổi lại**: HDOS không còn tự kéo dữ liệu về được. Bên thứ ba phải chủ động đẩy sang,
và tầng gold thì đọc nhờ của partner.

**Chỗ dễ sai nhất không phải hạ tầng, mà là niềm tin vào con số trên màn hình** —
ba tầng fallback làm dashboard không bao giờ trắng, kể cả khi chẳng có dữ liệu thật nào.
