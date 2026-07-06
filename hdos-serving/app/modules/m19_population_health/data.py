# M19 · Population Health Management — dữ liệu mẫu

KPIS = [
    {"label": "Tổng BN trong registry", "value": "17.8K", "trend": "▲ 1.2K tháng", "status": "info"},
    {"label": "Enrollment rate", "value": 82, "unit": "%", "trend": "Mục tiêu ≥80%", "status": "success"},
    {"label": "ER visit giảm", "value": -22, "unit": "%", "trend": "YoY trong registry", "status": "success"},
    {"label": "Hospitalization giảm", "value": -17, "unit": "%", "trend": "YoY", "status": "success"},
    {"label": "Patient engagement", "value": 54, "unit": "%", "trend": "App MAU của registry", "status": "info"},
]

RISK_STRATIFICATION = {
    "registry": "Đái tháo đường type 2",
    "total": 5042,
    "tiers": [
        {"tier": 1, "label": "Thấp", "count": 3025, "pct": 60, "action": "Ổn định · HbA1c <7"},
        {"tier": 2, "label": "Trung bình", "count": 1261, "pct": 25, "action": "Coach qua App"},
        {"tier": 3, "label": "Cao", "count": 605, "pct": 12, "action": "Case manager"},
        {"tier": 4, "label": "Rất cao", "count": 151, "pct": 3, "action": "Can thiệp sâu"},
    ],
}

PREVENTIVE_CARE = [
    {"program": "Khám sức khỏe định kỳ", "coverage_pct": 78},
    {"program": "Tầm soát ung thư ĐT", "coverage_pct": 62},
    {"program": "Tầm soát ung thư vú", "coverage_pct": 71},
    {"program": "Tầm soát cổ tử cung", "coverage_pct": 58},
    {"program": "Tiêm chủng trưởng thành", "coverage_pct": 48},
    {"program": "Khám mắt ĐTĐ hàng năm", "coverage_pct": 82},
]

EPIDEMIOLOGY = {
    "surveillance": [
        {"disease": "Cúm mùa", "new_cases_7d": 42, "status": "Baseline"},
        {"disease": "Sốt xuất huyết", "new_cases_7d": 18, "status": "▲ Tăng 40% · Watch"},
        {"disease": "COVID-like", "new_cases_7d": 8, "status": "Ổn định"},
    ],
    "early_warning": ("Sốt xuất huyết tăng 40% tại Cầu Giấy + Hoàn Kiếm — "
                      "gợi ý phun thuốc muỗi + truyền thông"),
}
