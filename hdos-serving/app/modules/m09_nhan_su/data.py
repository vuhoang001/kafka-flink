# M09 · Nhân sự & Credentialing — dữ liệu mẫu

KPIS = [
    {"label": "Tổng nhân sự", "value": 248, "trend": "BS:58 · ĐD:142 · KTV:28", "status": "info"},
    {"label": "Đang nghỉ/phép", "value": 8, "trend": "3.2% lực lượng", "status": "warning"},
    {"label": "Thiếu ca trực", "value": 3, "trend": "ICU, Tim mạch, Sản", "status": "critical"},
    {"label": "CCHN hết hạn 90 ngày", "value": 4, "trend": "Nhắc gia hạn", "status": "warning"},
]

SHIFTS = [
    {"dept": "ICU", "morning": 4, "afternoon": 3, "night": 2, "required": 5},
    {"dept": "Nội TH", "morning": 8, "afternoon": 6, "night": 4, "required": 8},
    {"dept": "Ngoại", "morning": 6, "afternoon": 5, "night": 3, "required": 6},
    {"dept": "Sản", "morning": 5, "afternoon": 4, "night": 3, "required": 6},
    {"dept": "Nhi", "morning": 4, "afternoon": 3, "night": 2, "required": 4},
    {"dept": "Tim mạch", "morning": 3, "afternoon": 2, "night": 2, "required": 4},
]

HR_ALERTS = [
    {"severity": "critical", "message": "ICU thiếu 1 ĐD ca chiều — cần bổ sung"},
    {"severity": "warning", "message": "BS. Đặng Giang (Tim mạch) nghỉ đột xuất"},
    {"severity": "warning", "message": "Sản khoa cần 1 ĐD ca đêm thứ 5"},
    {"severity": "info", "message": "4 NV hoàn thành CPR training tháng này"},
]

EXPIRING_CREDENTIALS = [
    {"staff": "BS. Đặng Thị Giang", "credential": "CCHN chuyên khoa Tim mạch",
     "expiry": "15/07/2026", "days_left": 85},
    {"staff": "ĐD. Lê Thị Cúc", "credential": "ACLS Provider",
     "expiry": "20/06/2026", "days_left": 61},
    {"staff": "BS. Phạm Minh Đức", "credential": "CCHN",
     "expiry": "05/07/2026", "days_left": 76},
    {"staff": "KTV. Vũ Văn Phong", "credential": "Chứng chỉ vận hành CT",
     "expiry": "30/06/2026", "days_left": 71},
]

PAYROLL_KPIS = [
    {"label": "Tổng quỹ lương T4", "value": 2.84, "unit": "tỷ", "trend": "248 NV"},
    {"label": "Phụ cấp trực", "value": 384, "unit": "tr", "trend": "1,248 ca"},
    {"label": "Thưởng KPI", "value": 126, "unit": "tr", "trend": "Top 20%"},
]
