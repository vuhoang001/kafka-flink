# M18 · Clinical Pathway Management — dữ liệu mẫu

KPIS = [
    {"label": "Pathways active", "value": 25, "trend": "5 nhóm bệnh", "status": "success"},
    {"label": "Coverage", "value": 87, "unit": "%", "trend": "BN đủ TC được gán", "status": "success"},
    {"label": "Compliance TB", "value": 85.3, "unit": "%", "trend": "Mục tiêu ≥85%", "status": "warning"},
    {"label": "Variance rate", "value": 12, "unit": "%", "trend": "<15%", "status": "info"},
]

ACTIVE_CASE = {
    "pathway": "STEMI",
    "patient": "Hoàng Văn Em",
    "bed": "TM-11",
    "door_to_balloon_expected": "72 phút (mục tiêu ≤90)",
    "team": "BS. Giang + BS. Phú",
    "stent": "DES Promus",
    "steps": [
        {"time": "T+00:00", "title": "BN vào ER — Chest pain onset 45 phút trước", "state": "done"},
        {"time": "T+05:00", "title": "ECG 12-lead: ST-elevation V2-V5 → STEMI confirmed", "state": "done"},
        {"time": "T+08:00", "title": "Aspirin 300mg + Ticagrelor 180mg (loading)", "state": "done"},
        {"time": "T+12:00", "title": "Troponin I, CK-MB, PT/INR, eGFR", "state": "done"},
        {"time": "T+15:00", "title": "Cath Lab Team activated — ê-kíp chạy", "state": "done"},
        {"time": "T+45:00", "title": "ĐANG DIỄN RA: Primary PCI — LAD stenting", "state": "current"},
        {"time": "T+90:00", "title": "TIMI 3 flow achieved · Bolus + maintenance heparin", "state": "pending"},
        {"time": "T+120", "title": "Chuyển CCU · Echo trong 24h", "state": "pending"},
    ],
}

COMPLIANCE_BY_GROUP = [
    {"group": "Tim mạch", "pathways": 5, "compliance_pct": 89},
    {"group": "Thần kinh", "pathways": 4, "compliance_pct": 87},
    {"group": "Cấp cứu/Hồi sức", "pathways": 4, "compliance_pct": 82},
    {"group": "Ung bướu", "pathways": 5, "compliance_pct": 84},
    {"group": "Phẫu thuật/Sản", "pathways": 7, "compliance_pct": 91},
]

OUTCOMES = [
    "Mortality giảm 14% (từ 2.3% → 2.0%)",
    "ALOS giảm 11% (5.8 → 5.2 ngày)",
    "30-day readmission giảm 18%",
    "Door-to-Needle Stroke: 78 → 52 phút",
    "Door-to-Balloon AMI: 92 → 68 phút",
    "SSI rate ERAS giảm 31%",
    "Hip fracture mổ ≤48h: 72% → 94%",
]

OUTCOME_VALUE = "~34.000 triệu VND tiết kiệm/năm + cứu thêm 42 sinh mạng/năm"
