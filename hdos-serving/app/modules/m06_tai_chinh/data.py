# M06 · Tài chính (RCM + DRG) — dữ liệu mẫu

KPIS = [
    {"label": "Doanh thu hôm nay", "value": 2.84, "unit": "tỷ", "trend": "67.6% KH ngày", "status": "warning"},
    {"label": "Doanh thu tháng 4", "value": 42.1, "unit": "tỷ", "trend": "84.2% KH", "status": "success"},
    {"label": "Sai lệch RPA phát hiện", "value": 12.5, "unit": "tr", "trend": "Khoa Nội 1.2%", "status": "critical"},
    {"label": "Đối soát BHYT tự động", "value": 91.2, "unit": "%", "trend": "▲ 2.1%", "status": "success"},
]

REVENUE_HOURLY = [
    {"hour": "6h", "billion": 0.08},
    {"hour": "7h", "billion": 0.24},
    {"hour": "8h", "billion": 0.38},
    {"hour": "9h", "billion": 0.45},
    {"hour": "10h", "billion": 0.52},
    {"hour": "11h", "billion": 0.61},
    {"hour": "12h", "billion": 0.42},
]

REVENUE_BREAKDOWN = [
    {"source": "BHYT", "pct": 43},
    {"source": "Viện phí", "pct": 38},
    {"source": "Dịch vụ", "pct": 15},
    {"source": "BH tư nhân", "pct": 4},
]

BILLING_ALERTS = [
    {"source": "Khoa Nội-01", "description": "Chỉ định vs thanh toán lệch 1.2%",
     "amount": "12.5 triệu", "detected": "RPA 09:45"},
    {"source": "BN26000398", "description": "Tạm ứng còn 8% — cần nạp",
     "amount": "2.1 triệu", "detected": "Trước XV"},
    {"source": "BHYT-0441", "description": "Sai mã ICD J18.9 → J22",
     "amount": "3.8 triệu", "detected": "RPA 08:20"},
]

RCM_STEPS = [
    {"step": 1, "name": "Registration", "metric": "100%", "state": "done"},
    {"step": 2, "name": "Eligibility", "metric": "98%", "state": "done"},
    {"step": 3, "name": "Pre-auth", "metric": "94%", "state": "done"},
    {"step": 4, "name": "Service", "metric": None, "state": "done"},
    {"step": 5, "name": "Charge", "metric": "99.4%", "state": "done"},
    {"step": 6, "name": "Coding", "metric": "91%", "state": "warn"},
    {"step": 7, "name": "Submission", "metric": None, "state": "done"},
    {"step": 8, "name": "Denial", "metric": "3.2%", "state": "warn"},
    {"step": 9, "name": "Payment", "metric": None, "state": "done"},
    {"step": 10, "name": "A/R", "metric": "42d", "state": "done"},
]

RCM_KPIS = [
    {"label": "Clean Claim Rate", "value": 94.8, "unit": "%", "target": "≥95%"},
    {"label": "Denial Rate", "value": 3.2, "unit": "%", "target": "<5%"},
    {"label": "Days in A/R", "value": 42, "target": "≤45 ngày"},
]

INSURANCE_CLAIMS = [
    {"claim_id": "BHYT-26-0841", "patient": "Nguyễn Văn An", "service": "ICU ngày",
     "amount": "8.5 tr", "result": "OK", "reason": None},
    {"claim_id": "BHYT-26-0840", "patient": "Trần Thị B", "service": "Phẫu thuật",
     "amount": "25 tr", "result": "Lỗi", "reason": "Sai ICD"},
    {"claim_id": "BHYT-26-0837", "patient": "Hoàng V.E", "service": "Siêu âm tim",
     "amount": "1.8 tr", "result": "Từ chối", "reason": "Sai khoa"},
]

DRG_KPIS = [
    {"label": "Tổng DRG groups", "value": 487, "trend": "Phân loại tự động"},
    {"label": "Case Mix Index", "value": 1.38, "trend": "Hạng I chuẩn 1.2+"},
    {"label": "DRG lỗ (tháng)", "value": 18, "trend": "Cần điều chỉnh"},
]

DRG_TOP = [
    {"code": "DRG-470", "name": "Thay khớp háng/gối", "cases_month": 42, "avg_cost": "28.5 tr",
     "byt_rate": "31 tr", "margin_pct": 8.8, "cmi_weight": 2.15},
    {"code": "DRG-330", "name": "Phẫu thuật đại tràng", "cases_month": 38, "avg_cost": "42.1 tr",
     "byt_rate": "38 tr", "margin_pct": -9.7, "cmi_weight": 1.95},
    {"code": "DRG-291", "name": "Suy tim có biến chứng", "cases_month": 67, "avg_cost": "18.2 tr",
     "byt_rate": "22 tr", "margin_pct": 20.9, "cmi_weight": 1.42},
    {"code": "DRG-064", "name": "Đột quỵ thiếu máu", "cases_month": 31, "avg_cost": "35.6 tr",
     "byt_rate": "42 tr", "margin_pct": 17.9, "cmi_weight": 1.78},
    {"code": "DRG-194", "name": "ĐTĐ type 2 biến chứng", "cases_month": 89, "avg_cost": "12.4 tr",
     "byt_rate": "14 tr", "margin_pct": 12.9, "cmi_weight": 0.98},
    {"code": "DRG-885", "name": "Tâm thần", "cases_month": 24, "avg_cost": "15.8 tr",
     "byt_rate": "13 tr", "margin_pct": -17.7, "cmi_weight": 0.85},
]

PROFITABILITY = [
    {"dept": "Tim mạch", "revenue": "8.4 tỷ", "direct_cost": "4.2 tỷ", "indirect_cost": "1.8 tỷ",
     "margin_pct": 28.6, "revenue_per_bed_day": "4.6 tr", "trend": "▲ 8%"},
    {"dept": "Ngoại khoa", "revenue": "6.8 tỷ", "direct_cost": "3.5 tỷ", "indirect_cost": "1.5 tỷ",
     "margin_pct": 26.5, "revenue_per_bed_day": "4.1 tr", "trend": "▲ 5%"},
    {"dept": "Nội TH", "revenue": "7.2 tỷ", "direct_cost": "4.1 tỷ", "indirect_cost": "2.0 tỷ",
     "margin_pct": 15.3, "revenue_per_bed_day": "3.2 tr", "trend": "= 0%"},
    {"dept": "Sản khoa", "revenue": "5.1 tỷ", "direct_cost": "2.8 tỷ", "indirect_cost": "1.4 tỷ",
     "margin_pct": 17.6, "revenue_per_bed_day": "3.5 tr", "trend": "▲ 3%"},
    {"dept": "Nhi khoa", "revenue": "3.8 tỷ", "direct_cost": "2.4 tỷ", "indirect_cost": "1.3 tỷ",
     "margin_pct": 2.6, "revenue_per_bed_day": "2.4 tr", "trend": "▼ 4%"},
    {"dept": "ICU", "revenue": "4.9 tỷ", "direct_cost": "3.1 tỷ", "indirect_cost": "1.4 tỷ",
     "margin_pct": 8.2, "revenue_per_bed_day": "6.8 tr", "trend": "▲ 2%"},
]
