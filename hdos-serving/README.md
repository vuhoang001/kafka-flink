# HDOS Serving API

Mock API (FastAPI) phục vụ **dữ liệu mẫu demo** cho app FOXAI HDOS v3.0 —
toàn bộ bảng/biểu đồ của 21 module + Executive Dashboard, tổ chức **mỗi module một thư mục**.

## Cấu trúc

```
hdos-serving/
├── requirements.txt
└── app/
    ├── main.py                 # FastAPI app, include tất cả router
    ├── shared/data.py          # Dữ liệu dùng chung (DEPTS, INPATIENTS, DRUGS, STAFF, EMS, ...)
    └── modules/
        ├── dashboard/          # Executive Dashboard
        ├── m01_kham_chua_benh/ # mỗi module: data.py (dữ liệu mẫu) + router.py (API)
        ├── m02_giuong_noi_tru/
        ├── ...
        └── m21_multi_hospital/
```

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
| M06 Tài chính | `/api/v1/m06` | `/kpis` `/revenue/hourly` `/revenue/breakdown` `/billing-alerts` `/rcm` `/insurance-claims` `/drg` `/profitability` |
| M07 Chuỗi cung ứng | `/api/v1/m07` | `/kpis` `/inventory?status=OUT` `/purchase-orders` `/vendors` `/cold-chain` `/tenders` |
| M08 Tài sản & TB | `/api/v1/m08` | `/kpis` `/lifecycle` `/rtls` `/maintenance` |
| M09 Nhân sự | `/api/v1/m09` | `/kpis` `/staff?dept=&status=` `/shifts` `/alerts` `/credentials/expiring` `/cme` `/payroll` |
| M10 Chất lượng & ATBN | `/api/v1/m10` | `/kpis` `/byt-criteria` `/hai` `/incidents` |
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

## Ví dụ

```bash
curl http://localhost:8000/api/v1/m02/inpatients?status=CRITICAL
curl http://localhost:8000/api/v1/m07/inventory?status=OUT
curl -X POST http://localhost:8000/api/v1/m15/chat \
     -H 'Content-Type: application/json' -d '{"message":"thuốc sắp hết"}'
```
