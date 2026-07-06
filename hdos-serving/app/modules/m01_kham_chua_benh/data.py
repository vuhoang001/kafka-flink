# M01 · Điều hành Khám chữa bệnh — dữ liệu mẫu

KPIS = [
    {"label": "Tổng lượt khám", "value": 1247, "trend": "▲ 12%", "status": "info"},
    {"label": "Chờ khám TB", "value": 23, "unit": "phút", "trend": "Chuẩn ≤15", "status": "warning"},
    {"label": "Chờ max", "value": 52, "unit": "phút", "trend": "Vượt ngưỡng", "status": "critical"},
    {"label": "Triage P1/P2/P3", "value": "3 / 8 / 14", "trend": "1 P1 trễ 7ph", "status": "warning"},
]

CLINIC_ROOMS = [
    {"room": "Nội TH-01", "wait_minutes": 22, "waiting_patients": 18, "status": "normal"},
    {"room": "Nội TH-02", "wait_minutes": 18, "waiting_patients": 12, "status": "normal"},
    {"room": "Nội TH-03", "wait_minutes": 45, "waiting_patients": 22, "status": "over"},
    {"room": "Ngoại-01", "wait_minutes": 15, "waiting_patients": 10, "status": "normal"},
    {"room": "Ngoại-02", "wait_minutes": 28, "waiting_patients": 16, "status": "warn"},
    {"room": "Sản-01", "wait_minutes": 12, "waiting_patients": 8, "status": "normal"},
    {"room": "Nhi-01", "wait_minutes": 19, "waiting_patients": 14, "status": "normal"},
    {"room": "Tim mạch-01", "wait_minutes": 35, "waiting_patients": 18, "status": "warn"},
]

FORECAST = [
    {"hour": "8h", "visits": 85, "forecast": False},
    {"hour": "9h", "visits": 120, "forecast": False},
    {"hour": "10h", "visits": 145, "forecast": False},
    {"hour": "11h", "visits": 132, "forecast": False},
    {"hour": "12h", "visits": 98, "forecast": False},
    {"hour": "13h", "visits": 160, "forecast": True},
    {"hour": "14h", "visits": 142, "forecast": True},
    {"hour": "15h", "visits": 115, "forecast": True},
]

PATIENT_FLOW = [
    {"stage": "Đăng ký", "count": 1247, "state": "done"},
    {"stage": "Chờ khám", "count": 312, "state": "warn"},
    {"stage": "Đang khám", "count": 89, "state": "done"},
    {"stage": "Chờ CLS", "count": 145, "state": "pending"},
    {"stage": "Nhận KQ", "count": 203, "state": "pending"},
    {"stage": "Kê đơn/NV", "count": 498, "state": "done"},
    {"stage": "Hoàn thành", "count": 498, "state": "done"},
]

EMERGENCY_CASES = [
    {"id": "CU-001", "patient": "Nguyễn Văn An", "triage": "P1", "waiting": "7 phút", "doctor": None, "status": "Chưa phân công"},
    {"id": "CU-002", "patient": "Trần Thị B.", "triage": "P1", "waiting": "3 phút", "doctor": "BS. Bình", "status": "Đang xử lý"},
    {"id": "CU-003", "patient": "Lê Văn C.", "triage": "P2", "waiting": "18 phút", "doctor": "BS. Đức", "status": "Đang xử lý"},
    {"id": "CU-004", "patient": "Phạm Thị D.", "triage": "P2", "waiting": "11 phút", "doctor": None, "status": "Chờ"},
    {"id": "CU-005", "patient": "Hoàng Văn E.", "triage": "P3", "waiting": "5 phút", "doctor": "BS. Giang", "status": "Đang xử lý"},
]
