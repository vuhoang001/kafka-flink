# M03 · Cận lâm sàng (XN + CĐHA) — dữ liệu mẫu

LAB_KPIS = [
    {"label": "Mẫu đang xử lý", "value": 284, "trend": "Huyết:98 SH:142 VS:44", "status": "info"},
    {"label": "TAT huyết học TB", "value": 26, "unit": "phút", "trend": "Chuẩn ≤30", "status": "success"},
    {"label": "TAT sinh hóa TB", "value": 52, "unit": "phút", "trend": "Chuẩn ≤45", "status": "warning"},
    {"label": "Critical Values đợi ack", "value": 2, "trend": "Troponin + Kali", "status": "critical"},
]

RAD_KPIS = [
    {"label": "Chỉ định hôm nay", "value": 184, "trend": "CT:48 MRI:12 XQ:102", "status": "info"},
    {"label": "TAT CT thường", "value": 1.4, "unit": "h", "trend": "Chuẩn ≤2h", "status": "success"},
    {"label": "Hàng chờ CT", "value": 6, "unit": "BN", "trend": "Cảnh báo ≥5", "status": "warning"},
    {"label": "PACS Storage", "value": 74, "unit": "%", "trend": "26% còn trống", "status": "info"},
]

AI_KPIS = [
    {"label": "AI Chest X-ray", "value": 92.4, "unit": "%", "trend": "Sensitivity", "status": "success"},
    {"label": "AI Brain CT Hemorrhage", "value": 89.1, "unit": "%", "trend": "Dice 0.87", "status": "success"},
    {"label": "Phim AI flag hôm nay", "value": 8, "trend": "Ưu tiên đọc", "status": "info"},
]

CRITICAL_VALUES = [
    {"patient": "Nguyễn Văn An", "mrn": "BN26000412", "test": "Troponin I",
     "result": "12.4 ng/mL", "reference": "<0.04", "doctor": "BS. Hà (ICU)",
     "ack_status": "Chưa ack · 8 phút", "severity": "critical"},
    {"patient": "Trần Thị Bình", "mrn": "BN26000398", "test": "Kali máu",
     "result": "2.2 mmol/L", "reference": "3.5-5.0", "doctor": "BS. Bình (Nội)",
     "ack_status": "Push 2 phút", "severity": "warning"},
]

TAT_BY_TYPE = [
    {"test_type": "Huyết học STAT", "tat_minutes": 26, "target_minutes": 30, "ok": True},
    {"test_type": "Huyết học thường", "tat_minutes": 45, "target_minutes": 60, "ok": True},
    {"test_type": "Sinh hóa STAT", "tat_minutes": 52, "target_minutes": 45, "ok": False},
    {"test_type": "Sinh hóa thường", "tat_minutes": 82, "target_minutes": 120, "ok": True},
    {"test_type": "Vi sinh (preliminary)", "tat_minutes": 18, "target_minutes": 24, "ok": True},
    {"test_type": "Miễn dịch", "tat_minutes": 95, "target_minutes": 120, "ok": True},
]

SAMPLE_PIPELINE = [
    {"stage": "Ordered", "count": 312},
    {"stage": "Collected", "count": 298},
    {"stage": "In Transit", "count": 42},
    {"stage": "Received", "count": 284},
    {"stage": "In Process", "count": 186},
    {"stage": "Final", "count": 98},
]

SAMPLE_QUALITY = {"rejection_rate_pct": 1.2, "rejection_target_pct": 2.0,
                  "qc_violations": 0, "delta_check_fail": 3}

IMAGING_ORDERS = [
    {"accession": "ACC-26041001", "patient": "Nguyễn Văn An", "mrn": "BN26000412",
     "modality": "CT Brain", "indication": "Loại trừ XHN", "status": "Đã chụp, chờ đọc", "radiologist": "BS. Thanh"},
    {"accession": "ACC-26041002", "patient": "Trần Thị Bình", "mrn": "BN26000398",
     "modality": "Chest X-ray", "indication": "Viêm phổi?", "status": "AI flag + đã đọc", "radiologist": "BS. Lan"},
    {"accession": "ACC-26041003", "patient": "Hoàng Văn Em", "mrn": "BN26000455",
     "modality": "CT Coronary", "indication": "Đau ngực", "status": "Đang chụp", "radiologist": None},
]

AI_FLAGS = [
    {"accession": "ACC-26041010", "patient": "Lê Văn K", "modality": "CT Brain",
     "finding": "Xuất huyết não thùy chẩm trái", "confidence": 94, "priority": "KHẨN"},
    {"accession": "ACC-26041011", "patient": "Phạm Thị M", "modality": "Chest CT",
     "finding": "Nốt phổi nghi U đường kính 11mm", "confidence": 87, "priority": "Cao"},
    {"accession": "ACC-26041012", "patient": "Vũ Thị N", "modality": "Chest X-ray",
     "finding": "Tràn khí màng phổi phải", "confidence": 91, "priority": "Cao"},
]
