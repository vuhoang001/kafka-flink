# M11 · Xe cấp cứu 115 (EMS) — dữ liệu mẫu

KPIS = [
    {"label": "Tổng xe đội", "value": 6, "trend": "2 BLS · 3 ALS · 1 MICU · 1 Nhi", "status": "info"},
    {"label": "Đang active", "value": 3, "trend": "1 đột quỵ · 1 AMI · 1 đa chấn thương", "status": "critical"},
    {"label": "Response Time P1", "value": 6.4, "unit": "phút", "trend": "Chuẩn ≤8 ph đô thị", "status": "success"},
    {"label": "Door-to-Needle", "value": 52, "unit": "phút", "trend": "Chuẩn ≤60 ph", "status": "success"},
    {"label": "Ca xử lý 24h", "value": 18, "trend": "P1:5 · P2:8 · P3:5", "status": "warning"},
]

ACTIVE_CASES = [
    {"vehicle": "ALS-07", "case": "Nghi đột quỵ", "priority": "P1",
     "patient": "Nguyễn Văn K, 67, Nam (CCCD xác thực)",
     "detail": "FAST + · NIHSS 14 · Khởi phát 28 phút",
     "eta": "4 phút", "pre_notification": "Stroke Team đã kích hoạt + CT reserved"},
    {"vehicle": "ALS-12", "case": "AMI STEMI", "priority": "P1",
     "patient": "Trần Văn M, 58, Nam",
     "detail": "ECG 12-lead: ST-elevation V2-V5 · Tại hiện trường: Aspirin + Heparin",
     "eta": "12 phút", "pre_notification": "Cath Lab activated"},
    {"vehicle": "MICU-01", "case": "Đa chấn thương", "priority": "P1",
     "patient": "TNGT xe máy · GCS 10",
     "detail": "HA 90/60 · SpO2 94%",
     "eta": "3 phút", "pre_notification": "Trauma Team, OR-08 ready"},
]

STROKE_TIMELINE = {
    "case": "BN ALS-07 — Quy trình 12 bước Stroke",
    "steps": [
        {"time": "T+00:00", "title": "Gọi 115 — Operator tiếp nhận, AI NLU nhận dạng 'đột quỵ'", "state": "done"},
        {"time": "T+00:45", "title": "AI Dispatch chọn ALS-07 (gần nhất, ETA 4 phút)", "state": "done"},
        {"time": "T+04:30", "title": "Xe đến hiện trường — FAST protocol", "state": "done"},
        {"time": "T+05:00", "title": "Xác nhận đột quỵ · Khởi phát 25 phút → trong Golden Window 4.5h", "state": "done"},
        {"time": "T+05:30", "title": "Paramedic quét CCCD → HDOS lookup MPI → pull lịch sử bệnh án", "state": "done"},
        {"time": "T+06:00", "title": "Pre-Notification đã gửi BV — Stroke Team kích hoạt · CT reserved · tPA chuẩn bị", "state": "current"},
        {"time": "T+08:00", "title": "Telemedicine BS trên xe ↔ BS Thần kinh BV", "state": "pending"},
        {"time": "T+12:00", "title": "Đến cửa cấp cứu — Stroke Team chờ sẵn với cáng", "state": "pending"},
        {"time": "T+13:00", "title": "Vào thẳng CT (bypass triage thường) — Door-to-CT 1 phút", "state": "pending"},
        {"time": "T+25:00", "title": "CT loại trừ XHN → đủ điều kiện tPA", "state": "pending"},
        {"time": "T+35:00", "title": "Bắt đầu truyền tPA — Door-to-Needle 22 phút (chuẩn ≤60)", "state": "pending"},
        {"time": "T+180", "title": "Chuyển Stroke Unit — theo dõi 24h", "state": "pending"},
    ],
}

MONTHLY_KPIS = [
    {"kpi": "Call-to-Dispatch (CTD)", "standard": "<90 giây", "actual": "52 giây", "status": "Đạt"},
    {"kpi": "Response Time P1 đô thị", "standard": "≤8 phút", "actual": "6.4 phút", "status": "Đạt"},
    {"kpi": "Response Time P1 ngoại ô", "standard": "≤15 phút", "actual": "13.8 phút", "status": "Cần cải thiện"},
    {"kpi": "On-Scene Time", "standard": "≤20 phút", "actual": "14.2 phút", "status": "Đạt"},
    {"kpi": "Door-to-Needle (Stroke)", "standard": "≤60 phút", "actual": "52 phút", "status": "Đạt"},
    {"kpi": "Door-to-Balloon (AMI)", "standard": "≤90 phút", "actual": "68 phút", "status": "Đạt"},
    {"kpi": "Pre-Notification Accuracy", "standard": "≥95%", "actual": "97.8%", "status": "Đạt"},
    {"kpi": "Vehicle Utilization", "standard": "55–70%", "actual": "62%", "status": "Tối ưu"},
]
