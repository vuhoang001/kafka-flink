# M03 · Cận lâm sàng (XN + CĐHA) — dữ liệu mẫu
#
# ĐÃ BỎ toàn bộ mock LIS/PACS (27/07/2026): 6 widget của tab Xét nghiệm và tab CĐHA
# giờ đọc số THẬT từ silver luồng ingest theo spec M03 — xem repository của từng
# slice trong `features/`. Giữ mock ở đây nữa là nguy hiểm chứ không phải an toàn:
# service sẽ lặng lẽ rơi về số bịa khi Trino lỗi, và không ai phân biệt được. Thay
# vào đó các endpoint trả rỗng + cờ `is_mock`/nhãn "chưa đọc được", để màn hình nói
# thật rằng nó không có dữ liệu.
#
# Chỉ còn phần AI Radiology là mock, vì spec M03 KHÔNG đề cập tới nó và cũng không
# có nguồn: chỉ số mô hình (sensitivity, Dice) là kết quả đánh giá mô hình chứ không
# nằm trong lakehouse, còn danh sách phim AI flag thì `fact_cdha` chưa có cột cờ AI.

AI_KPIS = [
    {"label": "AI Chest X-ray", "value": 92.4, "unit": "%", "trend": "Sensitivity", "status": "success"},
    {"label": "AI Brain CT Hemorrhage", "value": 89.1, "unit": "%", "trend": "Dice 0.87", "status": "success"},
    {"label": "Phim AI flag hôm nay", "value": 8, "trend": "Ưu tiên đọc", "status": "info"},
]

AI_FLAGS = [
    {"accession": "ACC-26041010", "patient": "Lê Văn K", "modality": "CT Brain",
     "finding": "Xuất huyết não thùy chẩm trái", "confidence": 94, "priority": "KHẨN"},
    {"accession": "ACC-26041011", "patient": "Phạm Thị M", "modality": "Chest CT",
     "finding": "Nốt phổi nghi U đường kính 11mm", "confidence": 87, "priority": "Cao"},
    {"accession": "ACC-26041012", "patient": "Vũ Thị N", "modality": "Chest X-ray",
     "finding": "Tràn khí màng phổi phải", "confidence": 91, "priority": "Cao"},
]
