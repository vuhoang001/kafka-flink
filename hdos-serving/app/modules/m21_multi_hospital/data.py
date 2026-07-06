# M21 · Multi-Hospital Governance — dữ liệu mẫu

KPIS = [
    {"label": "BV trong chuỗi", "value": 5, "trend": "Hybrid multi-tenant", "status": "info"},
    {"label": "Tổng giường", "value": 2450, "trend": "Toàn tập đoàn", "status": "success"},
    {"label": "Synergy savings", "value": 14.2, "unit": "%", "trend": "≥10% mục tiêu", "status": "success"},
    {"label": "Standardization", "value": 83, "unit": "%", "trend": "Process chuẩn hóa", "status": "info"},
    {"label": "CCC uptime", "value": 99.94, "unit": "%", "trend": "≥99.9%", "status": "success"},
]

SHARED_SERVICES = [
    {"function": "Centralized Procurement", "savings_pct": -12, "applied": "5/5 BV"},
    {"function": "Centralized LIS", "savings_pct": -42, "applied": "3/5 BV"},
    {"function": "Radiology Reading Pool", "savings_pct": -35, "applied": "5/5 BV"},
    {"function": "BHYT RPA Processing", "savings_pct": -58, "applied": "5/5 BV"},
    {"function": "Call Center 24/7", "savings_pct": -28, "applied": "5/5 BV"},
    {"function": "IT / Cybersecurity", "savings_pct": -41, "applied": "5/5 BV"},
]

TRANSFERS = {
    "last_30_days": 84,
    "avg_transfer_hours": 3.2,
    "target_hours": 4,
    "notes": [
        "Hồ sơ FHIR auto-shared · DICOM via DICOMweb",
        "BN không phải kê khai lại · Tiết kiệm 30 phút/ca",
        "Use case điển hình: BV-D (tuyến dưới) → BV-A (đầu ngành) cho ca ung thư phẫu thuật lớn",
    ],
}
