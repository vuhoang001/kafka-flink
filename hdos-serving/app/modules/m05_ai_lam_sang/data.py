# M05 · AI Lâm sàng (CDSS) — dữ liệu mẫu

KPIS = [
    {"label": "CDSS coverage đơn", "value": 96.2, "unit": "%", "trend": "Mục tiêu 100%", "status": "success"},
    {"label": "NEWS2 coverage BN", "value": 98, "unit": "%", "trend": "350 BN nội trú", "status": "success"},
    {"label": "Sepsis Alert 24h", "value": 12, "trend": "3 đã chuyển ICU", "status": "warning"},
    {"label": "Voice-to-text hôm nay", "value": 284, "unit": "bệnh án", "trend": "Accuracy 96.4%", "status": "info"},
    {"label": "CDSS override rate", "value": 8.2, "unit": "%", "trend": "BS override có lý do", "status": "info"},
]

CDSS_ALERTS = [
    {"severity": "CRITICAL", "patient": "Trần Thị B",
     "message": "Kê Furosemide 40mg nhưng K+ máu = 2.2 mmol/L (giảm)",
     "suggestion": "Bù Kali trước, hoặc dùng Spironolactone thay thế"},
    {"severity": "WARNING", "patient": None,
     "message": "Drug Interaction: Warfarin + Amoxicillin → Tăng INR",
     "suggestion": "Theo dõi chặt"},
    {"severity": "INFO", "patient": None,
     "message": "Gợi ý phác đồ: ICD-10 J18.9 (Viêm phổi)",
     "suggestion": "Amox/Clav 1g/8h × 7 ngày (BYT 2024)"},
]

SEPSIS_BUNDLE = [
    {"item": "Lactate đo trong 1h", "compliance_pct": 92},
    {"item": "Blood culture trước KS", "compliance_pct": 87},
    {"item": "Kháng sinh phổ rộng 1h", "compliance_pct": 79},
    {"item": "Truyền dịch 30ml/kg", "compliance_pct": 84},
    {"item": "HA mean ≥65 mmHg", "compliance_pct": 91},
]

SEPSIS_BUNDLE_OVERALL = {"overall_pct": 84.6, "target_pct": 90}

VOICE_EMR = {
    "notes_today": 284,
    "accuracy_pct": 96.4,
    "time_saved_hours_month": 480,
    "features": ["Auto-SOAP structure", "Nhận dạng tiếng Việt y khoa", "Thuật ngữ BYT 2024"],
}
