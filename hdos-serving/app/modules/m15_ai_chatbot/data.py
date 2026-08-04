# M15 · AI Chatbot & Voice Assistant — dữ liệu mẫu

SUGGESTIONS = [
    "Khoa nào chờ cao nhất?",
    "Doanh thu so tháng trước?",
    "5 điểm nổi bật hôm nay",
    "BS CMI cao nhất",
    "Thuốc sắp hết",
    "Forecast EOD",
]

# Rule-based Q&A giống CHAT_MAP trên UI — keyword: câu trả lời
CHAT_MAP = {
    "khoa nào chờ cao nhất": (
        "📊 Khoa có thời gian chờ cao nhất hôm nay:\n"
        "1. Nội TH phòng 03 — 45 phút (22 BN chờ) ⚠️\n"
        "2. Tim mạch-01 — 35 phút (18 BN)\n"
        "3. Ngoại-02 — 28 phút (16 BN)\n"
        "💡 Gợi ý: Mở thêm phòng Nội TH-04, điều BS Đức từ Ngoại sang hỗ trợ 90 phút."
    ),
    "doanh thu": (
        "💰 Doanh thu tháng 4/2026 so cùng kỳ:\n"
        "• Tháng 4/2026 (20 ngày): 42.100 triệu (84.2% KH)\n"
        "• Tháng 4/2025 (20 ngày): 38.600 triệu\n"
        "• Tăng trưởng: +9.1% YoY\n"
        "📈 Động lực chính: Tim mạch +15% · Ngoại khoa +12%\n"
        "⚠️ Cần chú ý: Nhi khoa giảm -4%"
    ),
    "nổi bật": (
        "📰 5 điểm nổi bật hôm nay:\n"
        "1. 🔴 ICU công suất 94% — cần điều giường (L3)\n"
        "2. 🟢 Doanh thu 2.840 triệu (84% KH ngày)\n"
        "3. 🚑 3 ca 115 active — 1 đột quỵ đang về (ETA 4 phút)\n"
        "4. ✅ RPA đối soát BHYT 91.2% (+2.1% tháng trước)\n"
        "5. ⚠️ 2 thuốc A-V hết kho (NaCl, Omeprazole) — đã auto-order"
    ),
    "cmi": (
        "🏆 Top 5 BS có CMI cao nhất Q1/2026:\n"
        "1. BS. Giang (Tim mạch) — CMI 2.15 · 42 ca DRG-470\n"
        "2. BS. Hà (ICU) — CMI 2.08 · 38 ca ICU\n"
        "3. BS. Bình (Nội TH) — CMI 1.92 · 67 ca DRG-291\n"
        "4. BS. Đức (Ngoại) — CMI 1.85 · 24 ca phẫu thuật\n"
        "5. BS. Em (Sản) — CMI 1.72 · 31 ca mổ lấy thai\n"
        "💡 CMI trung bình toàn viện: 1.38"
    ),
    "thuốc": (
        "💊 Thuốc cần đặt khẩn:\n"
        "🔴 HẾT KHO (A-V): NaCl 0.9% 500ml — 0/500 · Omeprazole 20mg — 0/100\n"
        "🟡 SẮP HẾT: Amlodipine 5mg — 8/50 · Atorvastatin 20mg — 12/40 · Dao điện đầu nhỏ — 8\n"
        "✅ Đã tạo PO-26-0890, 0891 — gửi NCC · Hỗ trợ từ kho BV-C trong 3 giờ"
    ),
    "forecast": (
        "📈 Dự báo doanh thu cuối ngày (EOD):\n"
        "• Đã đạt đến 14:00: 2.840 triệu\n"
        "• Dự báo đến 20:00 (ML model): 2.970 triệu\n"
        "• KH ngày: 4.2 tỷ → tỷ lệ đạt dự kiến 70.7%\n"
        "💡 Khuyến nghị: Đẩy mạnh ca chiều Tim mạch (còn 6 ca trống)"
    ),
}

FALLBACK = ("🤔 Em cần thêm thông tin. Anh có thể hỏi cụ thể hơn? "
            "Ví dụ: 'Khoa nào chờ cao nhất?', 'Doanh thu so tháng trước?', 'BS CMI cao nhất?'")

CLINICAL_FEATURES = [
    "Tra cứu bệnh án bằng giọng nói trong 2 giây",
    "Tóm tắt hồ sơ BN chuyển khoa (1 trang A4)",
    "CDSS tại điểm kê đơn (tích hợp M05)",
    "Voice-to-text bệnh án SOAP (accuracy 96.4%)",
    "Gợi ý phác đồ ICD-10 theo hướng dẫn BYT 2024",
    "Tra cứu thuốc tương tác + liều",
]

PATIENT_CHATBOT_STATS = {
    "conversations_month": 12458,
    "self_resolve_pct": 87,
    "languages": ["Việt", "Anh", "Hoa"],
    "features": [
        "Đặt lịch khám 24/7, AI hiểu triệu chứng → gợi ý BS",
        "Tra kết quả XN/CĐHA",
        "Nhắc uống thuốc, tái khám theo Care Plan",
        "Escalate nhân viên khi phức tạp (FCR 87%)",
    ],
}
