# M14 · Executive KPI Dashboard — 20 KPI chiến lược, 4 nhóm

KPI_GROUPS = {
    "clinical_quality": {
        "name": "Nhóm A — Chất lượng Lâm sàng",
        "kpis": [
            {"kpi": "Mortality Rate", "actual": "1.8%", "target": "<2%", "benchmark": "JCI <2%", "trend": "▼ 0.1", "status": "Đạt"},
            {"kpi": "30-day Readmission", "actual": "8.5%", "target": "<10%", "benchmark": "US 15.5%", "trend": "▼ 0.4", "status": "Đạt"},
            {"kpi": "HAI Rate /1000 PD", "actual": "4.1", "target": "<5", "benchmark": "WHO <5", "trend": "▼ 0.2", "status": "Đạt"},
            {"kpi": "Sepsis Bundle 1h", "actual": "84.6%", "target": "≥90%", "benchmark": "JCI ≥80%", "trend": "= 0", "status": "Cải thiện"},
            {"kpi": "Medication Error /1000", "actual": "2.4", "target": "<3", "benchmark": "ISMP <5", "trend": "▼ 0.2", "status": "Đạt"},
        ],
    },
    "operational": {
        "name": "Nhóm B — Hiệu quả Vận hành",
        "kpis": [
            {"kpi": "ALOS", "actual": "5.2 ngày", "target": "Theo DRG", "trend": "▼ 0.3", "status": "Tốt"},
            {"kpi": "Bed Turnover Rate", "actual": "64/năm", "target": "≥60", "trend": "▲ 2", "status": "Đạt"},
            {"kpi": "OR Utilization", "actual": "78%", "target": "75–85%", "trend": "▲ 1%", "status": "Tối ưu"},
            {"kpi": "Door-to-MD", "actual": "13 phút", "target": "<15 phút", "trend": "▼ 1", "status": "Đạt"},
            {"kpi": "Discharge before noon", "actual": "28%", "target": "≥30%", "trend": "= 0", "status": "Cải thiện"},
        ],
    },
    "financial": {
        "name": "Nhóm C — Tài chính",
        "kpis": [
            {"kpi": "Cost per Patient", "actual": "18.4 tr", "target": "Benchmark ngành", "trend": "▼ 2%", "status": "Tốt"},
            {"kpi": "Revenue per Bed/day", "actual": "3.8 tr", "target": "+5–10% YoY", "trend": "▲ 8%", "status": "Đạt"},
            {"kpi": "EBITDA Margin", "actual": "16.2%", "target": "≥15%", "trend": "▲ 0.8%", "status": "Đạt"},
            {"kpi": "Days in A/R", "actual": "42", "target": "≤45", "trend": "▼ 2", "status": "Đạt"},
            {"kpi": "Case Mix Index", "actual": "1.38", "target": "Theo hạng BV", "trend": "▲ 0.04", "status": "Đạt"},
        ],
    },
    "experience": {
        "name": "Nhóm D — Trải nghiệm & Thương hiệu",
        "kpis": [
            {"kpi": "Patient NPS", "actual": "68", "target": "≥60", "trend": "▲ 4", "status": "Đạt"},
            {"kpi": "Employee Satisfaction", "actual": "4.1/5", "target": "≥4.0", "trend": "▲ 0.1", "status": "Đạt"},
            {"kpi": "FCR", "actual": "87%", "target": "≥85%", "trend": "▲ 2", "status": "Đạt"},
            {"kpi": "App MAU", "actual": "42%", "target": "≥40%", "trend": "▲ 5", "status": "Đạt"},
            {"kpi": "Market Share khu vực", "actual": "18.2%", "target": "+2-3/năm", "trend": "▲ 1.8", "status": "Đạt"},
        ],
    },
}
