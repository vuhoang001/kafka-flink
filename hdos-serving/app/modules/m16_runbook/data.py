# M16 · Runbook & Incident Management — dữ liệu mẫu

KPIS = [
    {"label": "Đang active L3", "value": 2, "trend": "Cần xử lý ngay", "status": "critical"},
    {"label": "L2 active", "value": 3, "trend": "Đang xử lý", "status": "warning"},
    {"label": "L1 active", "value": 2, "trend": "Theo dõi", "status": "info"},
    {"label": "Đã xử lý 30 ngày", "value": 127, "trend": "MTTR TB 48 phút", "status": "success"},
    {"label": "Thư viện Runbook", "value": "30+", "trend": "Theo tất cả module", "status": "info"},
]

INCIDENTS = [
    {"id": "RB-ICU-01", "level": "L3", "sla": "15 phút", "module": "M02",
     "title": "BOR ICU > 90%",
     "detail": "ICU 94% · 22/24 giường · 3 BN chờ nhập · Trigger 3 phút trước",
     "raci": {"R": "ĐD trưởng ICU", "A": "Trưởng ICU", "C": "BGĐ", "I": "KHTH"},
     "steps": [
         "Kiểm tra danh sách BN ICU có thể chuyển khoa (ALOS > 5 ngày, NEWS2 < 3) — đã có 3 BN",
         "Chuyển BN ổn định sang HSTC ngoại (5 phút) — đang chuyển 1",
         "Kích hoạt 4 giường dự phòng ICU tầng 5 (10 phút)",
         "Nếu vẫn quá tải → kích hoạt L4 Disaster Plan + điều phối BV-B",
     ]},
    {"id": "RB-ER-01", "level": "L3", "sla": "5 phút", "module": "M01",
     "title": "Triage P1 chưa xử lý > 5 phút",
     "detail": "BN Nguyễn Văn An · Đau ngực + SpO2 86% · 7 phút chưa phân công BS",
     "raci": None,
     "steps": [
         "Kiểm tra BS cấp cứu đang rảnh — tìm thấy BS. Bình",
         "Phân công BS. Bình tiếp nhận ngay",
         "Gửi SMS + push notification",
     ]},
    {"id": "RB-DRUG-01", "level": "L2", "sla": None, "module": "M07",
     "title": "Hết kho NaCl 0.9% + Omeprazole",
     "detail": "2 thuốc A-V hết hoàn toàn · Auto-PO đã gửi NCC", "raci": None, "steps": []},
    {"id": "RB-FIN-01", "level": "L2", "sla": None, "module": "M06",
     "title": "Sai lệch BHYT Khoa Nội 1.2%",
     "detail": "15 hồ sơ · 12.5 triệu sai lệch · RPA phát hiện", "raci": None, "steps": []},
    {"id": "RB-HR-01", "level": "L2", "sla": None, "module": "M09",
     "title": "BS. Đặng Giang nghỉ đột xuất",
     "detail": "Ca chiều Tim mạch 15:00-23:00 chưa thay — AI đang tìm người thay",
     "raci": None, "steps": []},
    {"id": "RB-WAIT-01", "level": "L1", "sla": None, "module": "M01",
     "title": "Nội TH-03 chờ 38 phút",
     "detail": "22 BN chờ — vượt chuẩn 15 phút", "raci": None, "steps": []},
    {"id": "RB-DRUG-02", "level": "L1", "sla": None, "module": "M07",
     "title": "Amlodipine còn 8 hộp — dưới min 50",
     "detail": "Hết trong 3 ngày · EOQ đã tính", "raci": None, "steps": []},
]
