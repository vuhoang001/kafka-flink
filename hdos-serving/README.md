# HDOS Serving API

Mock API (FastAPI) phục vụ **dữ liệu mẫu demo** cho app FOXAI HDOS v3.0 —
toàn bộ bảng/biểu đồ của 21 module + Executive Dashboard, tổ chức **mỗi module một thư mục**.

## Cấu trúc

```
hdos-serving/
├── requirements.txt
├── seed/*.csv                  # bộ seed cố định 56 bảng (M01→M04, M06, M07, M10)
├── mysql/                      # NGUỒN THỨ HAI: cùng bộ đó dưới dạng database MySQL
├── tools/seed_reset.py         # XOÁ raw+silver rồi nạp lại seed — `make seed-reset`
├── tools/seed_build.py         # sinh lại bộ seed/*.csv
├── tools/mysql_source.py       # schema + đọc/ghi MySQL nguồn (sinh từ TABLE_SPECS)
├── tools/mysql_load.py         # dựng schema + nạp CSV vào MySQL — `make mysql-load`
└── app/
    ├── main.py                 # FastAPI app, include tất cả router
    ├── shared/data.py          # Dữ liệu dùng chung (DEPTS, INPATIENTS, DRUGS, STAFF, EMS, ...)
    └── modules/
        ├── dashboard/          # Executive Dashboard
        ├── ingest/             # NHẬN dimension bên thứ ba → raw zone (MinIO)
        ├── m01_kham_chua_benh/ # mỗi module: data.py (dữ liệu mẫu) + router.py (API)
        ├── m02_giuong_noi_tru/
        ├── ...
        └── m21_multi_hospital/
```

## Kiến trúc & tài liệu

Module **m01** đã tách theo **kiến trúc phân lớp (vertical slice)** — mỗi nghiệp vụ
một folder `features/<ten>/` gồm router/service/repository/schemas, phần dùng chung
ở `common/`, nguồn dữ liệu ở `app/core/`. Đây là khuôn mẫu để nhân bản cho các module khác.

- 🧭 **[../docs/hdos/QUY-TRINH-END-TO-END.md](../docs/hdos/QUY-TRINH-END-TO-END.md)** — quy trình xuyên suốt
  từ ingest tới màn hình front-end (mẫu m01): 9 chặng, ví dụ bám một trường qua 11 bước,
  công thức thêm cột / bảng / endpoint / module, bảng gỡ lỗi theo chặng.
- 📘 **[docs/HUONG-DAN-NGUOI.md](docs/HUONG-DAN-NGUOI.md)** — cho lập trình viên: kiến trúc,
  cách chạy, thêm nghiệp vụ end-to-end, đổi nguồn dữ liệu.
- 🤖 **[docs/HUONG-DAN-AI.md](docs/HUONG-DAN-AI.md)** — spec + template để AI tự sinh nghiệp vụ
  đúng khuôn (đọc file này trước khi thêm/sửa endpoint m01).
- 🧑‍🍳 **[docs/CONG-THUC.md](docs/CONG-THUC.md)** — cookbook thực hành: thêm 1 repository/method,
  **đổi query từ iceberg sang polaris**, thêm nguồn mới, chọn nguồn động, thay engine để test.
- 📥 **[docs/HUONG-DAN-INGEST.md](docs/HUONG-DAN-INGEST.md)** — ingest dữ liệu vào (raw + silver):
  endpoint, ingest bằng curl / **Excel** / mock, thêm bảng mới, kiểm chứng, reset.
- 📗 **[docs/BANG-DU-LIEU-INGEST.md](docs/BANG-DU-LIEU-INGEST.md)** — **từ điển dữ liệu**: mỗi
  dim/fact có trường gì (kiểu, bắt buộc/nullable, ý nghĩa) + payload JSON mẫu để ingest.

## Chạy

```bash
cd hdos-serving
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

- Swagger UI: http://localhost:8000/docs (đã bật CORS `*` để HTML gọi thẳng)
- Health: `GET /health`

## Chạy bằng Docker

Đã tích hợp vào `docker-compose.yaml` của repo (Dockerfile nằm ở `docker/hdos-serving/Dockerfile`):

```bash
# từ thư mục gốc repo
make hdos-up
# hoặc
docker compose up -d --build hdos-serving
```

Hoặc chạy độc lập không qua compose:

```bash
# từ thư mục gốc repo
docker build -t hdos-serving:latest -f docker/hdos-serving/Dockerfile hdos-serving
docker run -d --name hdos-serving --restart unless-stopped -p 8000:8000 hdos-serving:latest
```

Nếu server không có sẵn source code, build ở máy local rồi chuyển image sang:

```bash
# máy local
docker save hdos-serving:latest | gzip > hdos-serving.tar.gz
scp hdos-serving.tar.gz ubuntu@<server>:~

# trên server
docker load < hdos-serving.tar.gz
docker run -d --name hdos-serving --restart unless-stopped -p 8000:8000 hdos-serving:latest
```

## Danh sách API theo module

| Module | Prefix | Endpoints chính |
|---|---|---|
| Executive Dashboard | `/api/v1/dashboard` | `/kpis` `/bed-occupancy` `/alerts` `/patient-flow` `/revenue` `/ems` `/pathways` `/population-health` |
| M01 Khám chữa bệnh | `/api/v1/m01` | `/kpis` `/clinic-rooms` `/forecast` `/patient-flow` `/emergency-cases?triage=P1` |
| M02 Giường & Nội trú | `/api/v1/m02` | `/kpis` `/departments?name=ICU` `/inpatients?dept=&status=` `/inpatients/{mrn}` |
| M03 Cận lâm sàng | `/api/v1/m03` | `/lab/kpis` `/lab/critical-values` `/lab/tat` `/lab/sample-pipeline` `/radiology/kpis` `/radiology/orders` `/ai/kpis` `/ai/flags` |
| M04 Phẫu thuật & GM | `/api/v1/m04` | `/kpis` `/operating-rooms` `/active-surgery` `/supplies` |
| M05 AI Lâm sàng | `/api/v1/m05` | `/kpis` `/cdss-alerts` `/news2` `/sepsis-bundle` `/voice-emr` |
| M06 Tài chính | `/api/v1/m06` | `/kpis` `/kpis/detail?card=` `/revenue/hourly` `/revenue/breakdown` `/revenue/detail` `/billing-alerts` `/rcm/kpis` `/insurance-claims` |
| M07 Chuỗi cung ứng | `/api/v1/m07` | `/kpis` `/inventory?status=OUT` `/purchase-orders` `/vendors` `/cold-chain` `/tenders` |
| M08 Tài sản & TB | `/api/v1/m08` | `/kpis` `/lifecycle` `/rtls` `/maintenance` |
| M09 Nhân sự | `/api/v1/m09` | `/kpis` `/staff?dept=&status=` `/shifts` `/alerts` `/credentials/expiring` `/cme` `/payroll` |
| M10 Chất lượng & ATBN | `/api/v1/m10` | `/kpis` `/byt-criteria` `/byt-criteria/detail` `/hai` `/hai/detail` `/incidents` `/filters` |
| M11 EMS 115 | `/api/v1/m11` | `/kpis` `/vehicles?status=available` `/active-cases` `/stroke-timeline` `/monthly-kpis` |
| M12 Patient Journey | `/api/v1/m12` | `/kpis` `/journey-stages` `/channels` `/nps-touchpoints` `/customer-360` |
| M13 Ecosystem | `/api/v1/m13` | `/government-connections` `/private-partners` `/wearables` `/api-traffic` |
| M14 Executive KPI | `/api/v1/m14` | `/kpi-groups` `/kpi-groups/{group}` |
| M15 AI Chatbot | `/api/v1/m15` | `/suggestions` `POST /chat` `/clinical-features` `/patient-chatbot` |
| M16 Runbook | `/api/v1/m16` | `/kpis` `/incidents?level=L3&module=M07` `/incidents/{id}` |
| M17 Digital Twin | `/api/v1/m17` | `/kpis` `/floor-plan` `/scenarios` |
| M18 Clinical Pathway | `/api/v1/m18` | `/kpis` `/pathways` `/active-case` `/compliance-by-group` `/outcomes` |
| M19 Population Health | `/api/v1/m19` | `/kpis` `/registries` `/risk-stratification` `/preventive-care` `/epidemiology` |
| M20 Research | `/api/v1/m20` | `/kpis` `/trials` `POST /cohort` `/revenue` |
| M21 Multi-Hospital | `/api/v1/m21` | `/kpis` `/hospitals` `/benchmarking` `/shared-services` `/transfers` |

## Ingest Dimension (bên thứ ba bắn sang)

Khác với 21 module ở trên (chỉ ĐỌC dữ liệu mẫu), nhóm này **NHẬN** dữ liệu: bên
thứ ba POST một lô bản ghi, mỗi lần gọi ghi thành một object NDJSON mới trong raw
zone `s3://hdos-warehouse/hdos-raw/<ten_bang>/ingest_date=YYYY-MM-DD/`.
Append-only — không bao giờ đè file cũ, nên replay/đối soát được.

| Endpoint | Việc |
|---|---|
| `GET /api/v1/ingest/tables` | Danh mục 6 bảng + trường bắt buộc |
| `POST /api/v1/ingest/{table}` | Nhận một lô → 1 file raw |
| `GET /api/v1/ingest/{table}/batches` | Các lô đã nhận (mới nhất trước) |

6 bảng dimension: `dim_phong_ban` `dim_benh_nhan` `dim_nhan_vien`
`dim_trang_thai_xn` `dim_tt_thanh_toan` `dim_trang_thai_kham`.

1 bảng fact: `fact_kham_chua_benh` — mỗi dòng một lượt khám, 21 cột, trong đó 10
cột `time_*` (ISO-8601) dựng nên dòng chảy đăng ký → khám → CLS → y lệnh →
thanh toán → xuất thuốc → hoàn thành. Mọi KPI của M01 là HIỆU giữa hai mốc,
ví dụ `chờ khám = time_bat_dau_kham − time_dang_ky_kham`, nên 10 cột này bắt
buộc có mặt (được phép null khi lượt khám chưa đi tới bước đó). Không có cột
triage P1/P2/P3 — HIS Việt Nam không phân loại ưu tiên, đếm cấp cứu bằng
`is_ca_cap_cuu`.

```bash
curl -X POST http://localhost:8000/api/v1/ingest/dim_phong_ban \
     -H 'Content-Type: application/json' -H 'X-API-Key: <key>' \
     -d '{"rows":[{"ma_phong_ban":"PB01","ten_phong_ban":"Khoa Nội"}],"source":"his"}'
```

Validate ở mức vừa đủ: thiếu trường bắt buộc là **reject cả lô** (422), nhưng
trường lạ vẫn được giữ nguyên — raw phải bảo toàn payload gốc.

> `INGEST_API_KEY` chưa set thì endpoint để mở (tiện dev). **Production bắt buộc
> set**, không có nó thì ai cũng ghi được vào raw zone.

### Sinh mock data

Bộ seed **cố định** cho cả 56 bảng nằm ở `seed/*.csv`. Nạp bằng một lệnh:

```bash
make seed-reset-dry     # xem trước sẽ xoá/nạp gì
make seed-reset         # XOÁ SẠCH raw + silver (56 bảng) rồi nạp lại
```

Ba tính chất đáng để ý:

* **Cố định** — hai lần chạy ra đúng cùng một bộ dữ liệu, nên bug tái hiện được.
* **Tự dịch thời gian** — mốc neo trong CSV được dịch sao cho bằng lúc chạy, theo
  GIỜ VN. Không có bước này thì hôm sau mọi màn hình lọc `current_date` trống
  trơn và số phút chờ ra âm.
* **Đi đúng đường dữ liệu thật** — POST qua `/api/v1/ingest/<bảng>` (validate
  pydantic → raw NDJSON → upsert silver), không có nhánh code riêng nào cho seed.

Sinh lại chính bộ CSV đó: `tools/seed_build.py`.

#### Nguồn thứ hai: MySQL đóng vai hệ nguồn

Cùng bộ dữ liệu ấy còn có một bản **trong database** — 63 bảng MySQL có kiểu cột
và khoá chính, để thử đường "lấy dữ liệu từ DATABASE" thay vì từ file phẳng:

```bash
make mysql-up && make mysql-load   # dựng + đổ 63 bảng từ seed/*.csv
make mysql-check                   # chứng minh hai nguồn ra CÙNG payload
make seed-reset-mysql              # reset silver+raw, lần này đọc từ MySQL
```

Schema sinh từ `silver.TABLE_SPECS` nên không có bảng kiểu thứ hai để lệch; chỉ
bước lấy ô dữ liệu là khác, phần còn lại của đường ống dùng chung. Chi tiết:
**[mysql/README.md](mysql/README.md)**.

Các script sinh mock rời trước đây (`mockdata.py`, `mockdata_noitru.py`,
`seed_kcb_50.py`, `seed_noitru.py`, `seed_emergency_unassigned.py`,
`mockgen_m04.py`, `kcb_spec.py`, `reset_exam_silver.py`) **đã gỡ bỏ**: mỗi cái
sinh một bộ khác nhau nên chạy lẫn là khoá ngoại không khớp giữa các module.

Các bảng danh mục trạng thái sinh đúng tập giá trị đóng trong spec; phòng ban và
nhân viên lấy từ `app/shared/data.py` (DEPTS, STAFF) nên khớp với dữ liệu 21
module đang demo. Random có seed cố định (`--seed`) → chạy lại ra đúng bộ cũ.

## Ví dụ

```bash
curl http://localhost:8000/api/v1/m02/inpatients?status=CRITICAL
curl http://localhost:8000/api/v1/m07/inventory?status=OUT
curl -X POST http://localhost:8000/api/v1/m15/chat \
     -H 'Content-Type: application/json' -d '{"message":"thuốc sắp hết"}'
```
