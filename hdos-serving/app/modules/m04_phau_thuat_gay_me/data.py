# M04 · Phẫu thuật & Gây mê — dữ liệu mẫu

KPIS = [
    {"label": "Số phòng mổ", "value": 8, "trend": "6 đang mổ · 2 vệ sinh", "status": "info"},
    {"label": "OR Utilization", "value": 78, "unit": "%", "trend": "Mục tiêu 75-85%", "status": "success"},
    {"label": "Ca mổ hôm nay", "value": "24/28", "trend": "4 đã hoàn thành", "status": "info"},
    {"label": "SSI rate (30d)", "value": 1.8, "unit": "%", "trend": "Chuẩn <3%", "status": "success"},
]

OPERATING_ROOMS = [
    {"room": "OR-01", "state": "Đang mổ", "procedure": "Nội soi TM", "surgeon": "Dr Hà", "remaining": "45 phút"},
    {"room": "OR-02", "state": "Đang mổ", "procedure": "Cắt ruột thừa", "surgeon": "Dr Bình", "remaining": "20 phút"},
    {"room": "OR-03", "state": "Đang mổ", "procedure": "Thay khớp háng", "surgeon": "Dr Đức", "remaining": "90 phút"},
    {"room": "OR-04", "state": "Chuẩn bị", "procedure": "Sinh mổ lần 2", "surgeon": None, "remaining": "15 phút nữa bắt đầu"},
    {"room": "OR-05", "state": "Đang mổ", "procedure": "CABG", "surgeon": "Dr Giang", "remaining": "3h"},
    {"room": "OR-06", "state": "Đang mổ", "procedure": "Mổ lấy thai", "surgeon": "Dr Em", "remaining": "30 phút"},
    {"room": "OR-07", "state": "Vệ sinh", "procedure": "Vừa mổ xong Hernia", "surgeon": None, "remaining": "20 phút nữa sẵn sàng"},
    {"room": "OR-08", "state": "Sẵn sàng", "procedure": None, "surgeon": None, "remaining": "Dự phòng cấp cứu"},
]

ACTIVE_SURGERY_TIMELINE = {
    "room": "OR-05",
    "procedure": "CABG",
    "patient": "Lê Văn X",
    "team": "Dr Giang + Dr Phú + 2 ĐD",
    "expected_end": "12:30",
    "steps": [
        {"step": "Vào phòng", "time": "08:00", "state": "done"},
        {"step": "Gây mê", "time": "08:15", "state": "done"},
        {"step": "Rạch da", "time": "08:45", "state": "done"},
        {"step": "Đang mổ", "time": None, "state": "current"},
        {"step": "Đóng vết", "time": None, "state": "pending"},
        {"step": "PACU", "time": None, "state": "pending"},
    ],
}

OR_SUPPLIES = [
    {"item": "Chỉ phẫu thuật 3/0", "stock_pct": 85, "status": "OK"},
    {"item": "Gạc vô trùng", "stock_pct": 62, "status": "OK"},
    {"item": "Găng tay pt size 7", "stock_pct": 23, "status": "LOW"},
    {"item": "Dao điện đầu nhỏ", "stock_pct": 8, "status": "CRITICAL", "note": "Đã đặt auto-order → M07"},
    {"item": "Van tim sinh học", "stock_pct": 40, "status": "OK"},
]
