# M07 · Chuỗi cung ứng & Procurement — DỮ LIỆU MẪU của 4 widget chưa có nguồn.
#
# Chỉ còn phục vụ `features/legacy_widgets/` (PO · vendor · cold-chain · thầu).
# Endpoint đọc từ đây sẽ gắn `_mock: true` vào TỪNG DÒNG — xem docstring của
# `legacy_widgets/service.py`.
#
# ⚠️ KHÔNG dùng file này làm fallback cho /kpis, /inventory hay 3 endpoint mart
# partner. Ba nhóm đó đọc không được thì trả RỖNG kèm nhãn "chưa đọc được kho dữ
# liệu": một con số mẫu rơi vào chỗ của số thật là thứ không ai phát hiện ra được
# trên giao diện, và nó làm hỏng lòng tin vào cả những con số đang đúng.
#
# `KPIS` cũ ĐÃ BỎ: 4 card giờ tính từ `fact_ton_kho_snapshot` + `dim_thuoc_vtyt`
# (`features/stock_kpis/`), trong đó "sắp hết" so với `sl_ton_min` của từng mã
# thay vì ngưỡng chung 10 đơn vị như bản cũ.

PURCHASE_ORDERS = [
    {"po": "PO-26-0889", "vendor": "Dược Hà Nội", "item": "Paracetamol 500mg × 1000 vỉ",
     "value": "2.5 tr", "delivery_date": "21/04", "status": "Đang giao"},
    {"po": "PO-26-0888", "vendor": "DKSH VN", "item": "Insulin Glargine × 100 lọ",
     "value": "28 tr", "delivery_date": "22/04", "status": "Đã xác nhận"},
    {"po": "PO-26-0887", "vendor": "Việt Pháp", "item": "Băng gạc 10cm × 200 cuộn",
     "value": "800k", "delivery_date": "20/04", "status": "Đang giao"},
    {"po": "PO-26-0886", "vendor": "Dược Hà Nội", "item": "Amoxicillin 500mg × 500 hộp",
     "value": "5 tr", "delivery_date": "19/04", "status": "Đã nhận"},
    {"po": "PO-26-0885", "vendor": "BioCare", "item": "Dao điện đầu nhỏ × 50",
     "value": "12 tr", "delivery_date": "18/04", "status": "Khẩn · chờ giao"},
]

VENDORS = [
    {"vendor": "Dược Hà Nội", "quality": 9.2, "on_time_pct": 96.4, "price_score": 9.0,
     "compliance": "GDP", "grade": "A+"},
    {"vendor": "DKSH Việt Nam", "quality": 9.5, "on_time_pct": 98.1, "price_score": 8.5,
     "compliance": "GDP", "grade": "A+"},
    {"vendor": "Việt Pháp Medical", "quality": 8.8, "on_time_pct": 92.3, "price_score": 9.4,
     "compliance": "GDP", "grade": "A"},
    {"vendor": "BioCare", "quality": 7.5, "on_time_pct": 88.0, "price_score": 9.2,
     "compliance": "GDP", "grade": "B+"},
    {"vendor": "MediFast", "quality": 6.8, "on_time_pct": 78.5, "price_score": 9.6,
     "compliance": "Review", "grade": "C · Review"},
]

COLD_CHAIN = [
    {"unit": "Tủ vaccine chính", "temp_c": 4.2, "range": "2-8°C", "status": "OK"},
    {"unit": "Tủ vaccine phụ", "temp_c": 3.8, "range": "2-8°C", "status": "OK"},
    {"unit": "Tủ Insulin tầng 3", "temp_c": 8.5, "range": "2-8°C", "status": "WATCH",
     "note": "Lệch 0.5°C — cảnh báo L1"},
    {"unit": "Tủ -20°C (mRNA)", "temp_c": -21, "range": "-20°C", "status": "OK"},
]

TENDERS = [
    {"tender": "Thuốc KS Q3/2026", "value": "12.500 triệu", "registered_vendors": 8,
     "deadline": "25/04/2026", "status": "Đang mở"},
    {"tender": "Vật tư tiêu hao 6 tháng", "value": "6.200 triệu", "registered_vendors": 12,
     "deadline": "28/04/2026", "status": "Đang mở"},
    {"tender": "Máy xét nghiệm sinh hóa", "value": "18.000 triệu", "registered_vendors": 5,
     "deadline": "30/04/2026", "status": "Chấm thầu AI"},
]
