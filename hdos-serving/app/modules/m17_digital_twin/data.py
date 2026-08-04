# M17 · Digital Twin Hospital — dữ liệu mẫu

KPIS = [
    {"label": "Đồng bộ realtime", "value": 12, "unit": "ms", "trend": "Kafka CDC", "status": "info"},
    {"label": "Accuracy forecast", "value": 93, "unit": "%", "trend": "BOR, ALOS", "status": "success"},
    {"label": "Monte Carlo runs", "value": "10K", "trend": "Mỗi scenario", "status": "info"},
    {"label": "Scenarios run tháng", "value": 47, "trend": "BGĐ + Operations", "status": "info"},
    {"label": "Decision saved", "value": 8000, "unit": "triệu", "trend": "Q1/2026", "status": "success"},
]

FLOOR_PLAN = {
    "floor": "Tầng 4 (ICU + HSTC)",
    "rooms": [
        {"room": "ICU-01", "load": "full", "occupancy_pct": 94, "note": "BN Nguyễn Văn An · NEWS2 8"},
        {"room": "ICU-02", "load": "full", "occupancy_pct": 94, "note": "BN ổn định"},
        {"room": "ICU-03", "load": "full", "occupancy_pct": 94, "note": "BN Sepsis"},
        {"room": "ICU-04", "load": "full", "occupancy_pct": 94, "note": "Chờ xuất viện"},
        {"room": "ICU-05", "load": "full", "occupancy_pct": 94, "note": None},
        {"room": "ICU-06", "load": "full", "occupancy_pct": 94, "note": None},
        {"room": "HSTC-01", "load": "high", "occupancy_pct": 82, "note": None},
        {"room": "HSTC-02", "load": "high", "occupancy_pct": 82, "note": None},
        {"room": "HSTC-03", "load": "high", "occupancy_pct": 82, "note": None},
        {"room": "PACU", "load": "normal", "occupancy_pct": 50, "note": None},
        {"room": "Phòng thuốc", "load": "normal", "occupancy_pct": None, "note": None},
        {"room": "Kho", "load": "low", "occupancy_pct": None, "note": None},
        {"room": "Kỹ thuật", "load": "normal", "occupancy_pct": None, "note": None},
        {"room": "WC", "load": "normal", "occupancy_pct": None, "note": None},
        {"room": "Phòng ăn", "load": "low", "occupancy_pct": None, "note": None},
        {"room": "Chờ", "load": "low", "occupancy_pct": None, "note": None},
    ],
}

SCENARIOS = [
    {"id": 1, "name": "Capacity Planning", "description": "Tăng giường ICU 24→32",
     "predictions": ["ALOS giảm 0.6 ngày", "BOR ổn định 78%", "CAPEX 12.000 triệu · ROI 2.4 năm"]},
    {"id": 2, "name": "Đại dịch cúm", "description": "Mô phỏng bùng phát 3x",
     "predictions": ["Cần +40 giường cách ly", "Oxy lỏng +85%", "Nhân lực +32% (15 ngày)"]},
    {"id": 3, "name": "Đầu tư MRI", "description": "Mua MRI 3T (45.000 triệu)",
     "predictions": ["Payback 3.2 năm", "+8.200 triệu doanh thu/năm", "Giảm chuyển viện CĐHA 40%"]},
]

SUMMARY = {"scenarios_month": 47, "decisions_based": 12, "value_saved": "8.000 triệu"}
