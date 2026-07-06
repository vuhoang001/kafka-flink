# M13 · Ecosystem Integration — dữ liệu mẫu

GOVERNMENT_CONNECTIONS = [
    {"name": "BYT eHealth Platform", "status": "Live", "note": "99.2% uptime"},
    {"name": "BHXH — Cổng giám định", "status": "Live", "note": "API v2.1"},
    {"name": "Cục Quản lý Dược", "status": "Live", "note": "ADR reporting"},
    {"name": "CDC — Dịch bệnh", "status": "Live", "note": "TT54/2015"},
    {"name": "Sở Y tế", "status": "Live", "note": "Báo cáo định kỳ"},
]

PRIVATE_PARTNERS = [
    {"name": "Bảo Việt Healthcare", "status": "Live", "note": None},
    {"name": "Manulife Health", "status": "Live", "note": None},
    {"name": "AIA Vietnam", "status": "UAT", "note": None},
    {"name": "eDoctor (Telemedicine)", "status": "Live", "note": None},
    {"name": "Pharmacity", "status": "Live", "note": "e-prescription"},
    {"name": "Long Châu", "status": "Live", "note": None},
]

WEARABLES = {
    "connected_patients": 1248,
    "device_share": {"Apple Watch": 42, "Fitbit": 28, "Garmin": 18, "Khác": 12},
    "observations_per_day": 28000,
    "alerts_24h": {"total": 18, "afib": 5, "sleep_apnea": 8, "other": 5},
    "example": ("BN Nguyễn Thị H (THA) — Apple Watch phát hiện AFib lần 3 trong tuần "
                "→ Auto-alert BS Tim mạch → Chỉ định siêu âm tim + holter"),
}

API_TRAFFIC = [
    {"api": "BHXH eligibility", "calls_24h": 12482},
    {"api": "BYT eHealth sync", "calls_24h": 8214},
    {"api": "Wearable streaming", "calls_24h": 28438},
    {"api": "Pharmacy e-Rx", "calls_24h": 4826},
    {"api": "Telemedicine API", "calls_24h": 1847},
]
