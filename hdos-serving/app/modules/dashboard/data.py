# Executive Dashboard — dữ liệu mẫu

KPIS = [
    {"label": "Lượt khám hôm nay", "value": 1247, "trend": "▲ 12% so hôm qua", "status": "info"},
    {"label": "Doanh thu", "value": 2840, "unit": "triệu", "trend": "84% KH ngày", "status": "warning"},
    {"label": "BN nội trú", "value": 350, "trend": "▲ 8 từ sáng", "status": "info"},
    {"label": "BOR toàn viện", "value": 87, "unit": "%", "trend": "⚠ ICU 94%", "status": "warning"},
    {"label": "Cảnh báo active", "value": 7, "trend": "2 L3 cần xử lý", "status": "critical"},
    {"label": "Xe 115 hoạt động", "value": 6, "trend": "3 đang active", "status": "success"},
]

PATIENT_FLOW = [
    {"stage": "Đăng ký", "count": 1247},
    {"stage": "Chờ khám", "count": 312},
    {"stage": "Đang khám", "count": 89},
    {"stage": "Chờ CLS", "count": 145},
    {"stage": "Nhận KQ", "count": 203},
    {"stage": "Thanh toán", "count": 498},
]

REVENUE_BREAKDOWN = [
    {"source": "BHYT", "actual_pct": 42, "plan_pct": 43},
    {"source": "Viện phí", "actual_pct": 37, "plan_pct": 38},
    {"source": "Dịch vụ", "actual_pct": 15, "plan_pct": 15},
    {"source": "BH tư nhân", "actual_pct": 6, "plan_pct": 4},
]

REVENUE_SUMMARY = {
    "today_billion": 2.84,
    "plan_billion": 4.2,
    "forecast_eod_billion": 2.97,
    "note": "Cập nhật 15 phút · Forecast AI cuối ngày",
}
