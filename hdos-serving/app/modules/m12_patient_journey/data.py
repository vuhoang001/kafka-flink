# M12 · Patient Journey & Omni-channel — dữ liệu mẫu

KPIS = [
    {"label": "NPS tổng thể", "value": 68, "trend": "Mục tiêu ≥60", "status": "success"},
    {"label": "App MAU", "value": 42, "unit": "%", "trend": "▲ 5% tháng trước", "status": "info"},
    {"label": "Zalo subscribers", "value": "28.4K", "trend": "▲ 2.1K", "status": "info"},
    {"label": "FCR rate", "value": 87, "unit": "%", "trend": "≥85%", "status": "success"},
    {"label": "Complaints mở", "value": 12, "trend": "6 đang xử lý", "status": "warning"},
]

JOURNEY_STAGES = [
    {"stage": 1, "name": "Awareness", "channel": "Web/FB/Google", "state": "done"},
    {"stage": 2, "name": "Research", "channel": "So sánh BS", "state": "done"},
    {"stage": 3, "name": "Booking", "channel": "App/Zalo/Call", "state": "done"},
    {"stage": 4, "name": "Visit", "channel": "Check-in QR", "state": "warn"},
    {"stage": 5, "name": "Post-visit", "channel": "Kết quả App", "state": "done"},
    {"stage": 6, "name": "Continuity", "channel": "Wearable", "state": "done"},
    {"stage": 7, "name": "Advocacy", "channel": "NPS/Referral", "state": "done"},
]

CHANNELS = [
    {"channel": "App BN", "share_pct": 42},
    {"channel": "Zalo Mini App", "share_pct": 28},
    {"channel": "Website Portal", "share_pct": 15},
    {"channel": "Hotline", "share_pct": 9},
    {"channel": "Kiosk BV", "share_pct": 6},
]

NPS_TOUCHPOINTS = [
    {"touchpoint": "Đặt lịch App", "score": 4.3},
    {"touchpoint": "Check-in", "score": 4.1},
    {"touchpoint": "Khám BS", "score": 4.5},
    {"touchpoint": "Xét nghiệm", "score": 3.7},
    {"touchpoint": "Nhận thuốc", "score": 4.2},
    {"touchpoint": "Thanh toán", "score": 4.4},
]

CUSTOMER_360 = {
    "name": "Nguyễn Thị H",
    "mrn": "BN26000234",
    "age": 52,
    "gender": "Nữ",
    "cccd": "001183001234",
    "bhyt": "HN4010123456789",
    "address": "Cầu Giấy, HN",
    "visit_history": [
        {"date": "12/03/26", "detail": "Khám Tim mạch · BS Giang"},
        {"date": "20/01/26", "detail": "Sinh mổ lần 2"},
        {"date": "15/11/25", "detail": "Khám nội · THA"},
    ],
    "total_visits_2y": 8,
    "recent_interactions": [
        "Đặt lịch qua Zalo 18/04",
        "App MAU: Active hàng ngày",
        "NPS trung bình: 4.4/5",
    ],
    "ltv_estimate": "45 triệu VND",
}
