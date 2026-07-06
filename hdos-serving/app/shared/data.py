# ─────────────────────────────────────────────────────────────
# Dữ liệu mẫu DÙNG CHUNG giữa nhiều module (trích từ HDOS HTML)
# Tương ứng các const JS: DEPTS, ALERTS, INPATIENTS, DRUGS,
# STAFF, EMS_VEHICLES, HOSPITALS, PATHWAYS, REGISTRIES
# ─────────────────────────────────────────────────────────────

DEPTS = [
    {"name": "ICU", "beds": 24, "occupied": 22, "type": "critical"},
    {"name": "Nội tổng hợp", "beds": 60, "occupied": 51, "type": "med"},
    {"name": "Ngoại khoa", "beds": 50, "occupied": 39, "type": "surg"},
    {"name": "Sản khoa", "beds": 50, "occupied": 32, "type": "ob"},
    {"name": "Nhi khoa", "beds": 40, "occupied": 28, "type": "peds"},
    {"name": "Tim mạch", "beds": 30, "occupied": 27, "type": "cardio"},
    {"name": "Thần kinh", "beds": 25, "occupied": 18, "type": "neuro"},
    {"name": "Ung bướu", "beds": 35, "occupied": 28, "type": "onco"},
    {"name": "Chỉnh hình", "beds": 40, "occupied": 24, "type": "ortho"},
    {"name": "Mắt-TMH", "beds": 30, "occupied": 14, "type": "spec"},
]

ALERTS = [
    {"id": 1, "level": "L3", "title": "ICU công suất 94% — vượt ngưỡng L3",
     "detail": "22/24 giường · 3 BN chờ · thiếu 1 BS ca đêm", "elapsed": "3 phút", "runbook": "rb-icu"},
    {"id": 2, "level": "L3", "title": "Triage P1 chưa xử lý 7 phút — BN Nguyễn Văn An",
     "detail": "Đau ngực, SpO2 86%, chưa phân công BS", "elapsed": "7 phút", "runbook": "rb-p1"},
    {"id": 3, "level": "L2", "title": "NaCl 0.9% 500ml hết kho — cần đặt khẩn",
     "detail": "Tồn 0/500 · EOQ: 500 chai", "elapsed": "15 phút", "runbook": "rb-drug"},
    {"id": 4, "level": "L2", "title": "Sai lệch thanh toán BHYT — Khoa Nội 1.2%",
     "detail": "15 hồ sơ · 12.5 triệu · RPA phát hiện", "elapsed": "30 phút", "runbook": None},
    {"id": 5, "level": "L2", "title": "BS. Đặng Giang nghỉ đột xuất — Tim mạch thiếu ca",
     "detail": "Ca chiều 15:00-23:00 · chưa thay", "elapsed": "1 giờ", "runbook": None},
    {"id": 6, "level": "L1", "title": "Phòng Nội TH-03 chờ 38 phút",
     "detail": "22 BN chờ · chuẩn ≤15 phút", "elapsed": "45 phút", "runbook": None},
    {"id": 7, "level": "L1", "title": "Amlodipine 5mg còn 8 hộp — cần đặt",
     "detail": "Min: 50 hộp · hết trong 3 ngày", "elapsed": "2 giờ", "runbook": None},
]

INPATIENTS = [
    {"name": "Nguyễn Văn An", "mrn": "BN26000412", "dept": "ICU", "bed": "ICU-03",
     "admitted": "18/04", "alos": 2, "news2": 8, "status": "CRITICAL", "icd": "J18.9", "pathway": "Sepsis"},
    {"name": "Trần Thị Bình", "mrn": "BN26000398", "dept": "Nội TH", "bed": "NTH-15",
     "admitted": "16/04", "alos": 4, "news2": 5, "status": "SEPSIS", "icd": "A41.9", "pathway": "Sepsis"},
    {"name": "Lê Minh Cường", "mrn": "BN26000441", "dept": "Ngoại", "bed": "NG-08",
     "admitted": "19/04", "alos": 1, "news2": 2, "status": "OK", "icd": "K35.80", "pathway": "Appendicitis"},
    {"name": "Phạm Thị Dung", "mrn": "BN26000455", "dept": "Sản", "bed": "SAN-04",
     "admitted": "20/04", "alos": 0, "news2": 1, "status": "DISCHARGE", "icd": "O80", "pathway": None},
    {"name": "Hoàng Văn Em", "mrn": "BN26000467", "dept": "Tim mạch", "bed": "TM-11",
     "admitted": "15/04", "alos": 5, "news2": 4, "status": "OK", "icd": "I21.4", "pathway": "STEMI"},
    {"name": "Ngô Thị Nga", "mrn": "BN26000501", "dept": "ICU", "bed": "ICU-07",
     "admitted": "20/04", "alos": 0, "news2": 9, "status": "CRITICAL", "icd": "I63.9", "pathway": "Stroke"},
    {"name": "Vũ Quang Huy", "mrn": "BN26000512", "dept": "Nội TH", "bed": "NTH-22",
     "admitted": "19/04", "alos": 1, "news2": 3, "status": "OK", "icd": "J44.1", "pathway": "COPD"},
]

DRUGS = [
    {"name": "NaCl 0.9% 500ml", "abc_ved": "A-V", "current": 0, "min": 500, "expiry": "2026-12-31", "status": "OUT"},
    {"name": "Omeprazole 20mg", "abc_ved": "A-V", "current": 0, "min": 100, "expiry": "2027-03-15", "status": "OUT"},
    {"name": "Amlodipine 5mg", "abc_ved": "A-E", "current": 8, "min": 50, "expiry": "2027-01-20", "status": "LOW"},
    {"name": "Atorvastatin 20mg", "abc_ved": "B-E", "current": 12, "min": 40, "expiry": "2026-11-30", "status": "LOW"},
    {"name": "Insulin Glargine", "abc_ved": "A-V", "current": 45, "min": 30, "expiry": "2026-05-10", "status": "OK"},
    {"name": "Paracetamol 500mg", "abc_ved": "C-E", "current": 850, "min": 200, "expiry": "2027-08-20", "status": "OK"},
    {"name": "Amoxicillin 500mg", "abc_ved": "B-D", "current": 320, "min": 100, "expiry": "2027-04-15", "status": "OK"},
    {"name": "Metformin 500mg", "abc_ved": "B-E", "current": 240, "min": 80, "expiry": "2027-06-30", "status": "OK"},
    {"name": "Heparin 5000UI", "abc_ved": "A-V", "current": 120, "min": 50, "expiry": "2026-06-15", "status": "OK"},
    {"name": "tPA (Alteplase)", "abc_ved": "A-V", "current": 15, "min": 10, "expiry": "2026-09-30", "status": "OK"},
]

STAFF = [
    {"name": "BS. Nguyễn Thị Hà", "title": "Bác sĩ CKI", "dept": "ICU", "kpi": 94, "cert_expiry": "2026-12", "status": "ON", "cme_hours": 52},
    {"name": "BS. Trần Văn Bình", "title": "Bác sĩ CKII", "dept": "Nội TH", "kpi": 91, "cert_expiry": "2027-03", "status": "ON", "cme_hours": 68},
    {"name": "ĐD. Lê Thị Cúc", "title": "Điều dưỡng", "dept": "ICU", "kpi": 88, "cert_expiry": "2026-08", "status": "ON", "cme_hours": 44},
    {"name": "BS. Phạm Minh Đức", "title": "Bác sĩ", "dept": "Ngoại", "kpi": 85, "cert_expiry": "2026-11", "status": "OFF", "cme_hours": 38},
    {"name": "ĐD. Hoàng Thị Em", "title": "Điều dưỡng", "dept": "Sản", "kpi": 92, "cert_expiry": "2027-01", "status": "ON", "cme_hours": 51},
    {"name": "BS. Đặng Thị Giang", "title": "Bác sĩ CKI", "dept": "Tim mạch", "kpi": 87, "cert_expiry": "2026-09", "status": "LEAVE", "cme_hours": 42},
    {"name": "KTV. Vũ Văn Phong", "title": "KTV XN", "dept": "XN", "kpi": 90, "cert_expiry": "2027-06", "status": "ON", "cme_hours": 36},
    {"name": "ĐD. Ngô Văn Hùng", "title": "Điều dưỡng", "dept": "Nhi", "kpi": 86, "cert_expiry": "2026-10", "status": "ON", "cme_hours": 48},
]

EMS_VEHICLES = [
    {"id": "ALS-07", "type": "ALS", "status": "dispatched", "location": "Cầu Giấy",
     "eta": "4 phút", "crew": "BS. Trần A + ĐD", "patient": "Đột quỵ, NIHSS 14"},
    {"id": "BLS-03", "type": "BLS", "status": "available", "location": "Base trung tâm",
     "eta": None, "crew": "Paramedic", "patient": None},
    {"id": "MICU-01", "type": "MICU", "status": "transporting", "location": "Hoàn Kiếm → BV",
     "eta": "3 phút", "crew": "BS HSTC + 2 ĐD", "patient": "Đa chấn thương GCS 10"},
    {"id": "ALS-12", "type": "ALS", "status": "onscene", "location": "Hai Bà Trưng",
     "eta": None, "crew": "BS + ĐD", "patient": "Nhồi máu cơ tim"},
    {"id": "BLS-08", "type": "BLS", "status": "available", "location": "Base Cầu Giấy",
     "eta": None, "crew": "Paramedic", "patient": None},
    {"id": "PED-02", "type": "Nhi", "status": "returning", "location": "Đang về base",
     "eta": "12 phút", "crew": "BS Nhi + ĐD", "patient": "Đã bàn giao"},
]

HOSPITALS = [
    {"code": "BV-A", "name": "BV Đa khoa TP", "bor": 87, "alos": 5.2, "nps": 68, "margin": 16.2, "readmission": 8.5, "best": False},
    {"code": "BV-B", "name": "BV Sản Nhi", "bor": 72, "alos": 6.8, "nps": 52, "margin": 12.8, "readmission": 12.3, "best": False},
    {"code": "BV-C", "name": "BV Tim mạch", "bor": 91, "alos": 4.9, "nps": 71, "margin": 18.4, "readmission": 9.1, "best": True},
    {"code": "BV-D", "name": "BV Ung bướu", "bor": 82, "alos": 7.3, "nps": 64, "margin": 15.1, "readmission": 7.8, "best": False},
    {"code": "BV-E", "name": "BV Đa khoa Q1", "bor": 78, "alos": 5.5, "nps": 61, "margin": 13.6, "readmission": 10.2, "best": False},
]

PATHWAYS = [
    {"id": "PW-STEMI", "name": "STEMI — Nhồi máu cơ tim ST chênh", "cases": 24, "compliance": 91.7,
     "kpi": "Door-to-Balloon 68 phút", "outcome": "Mortality 4.2%"},
    {"id": "PW-STROKE", "name": "Acute Ischemic Stroke", "cases": 31, "compliance": 87.1,
     "kpi": "Door-to-Needle 52 phút", "outcome": "mRS ≤2: 58%"},
    {"id": "PW-SEPSIS", "name": "Sepsis 1h Bundle", "cases": 156, "compliance": 84.0,
     "kpi": "Bundle 1h: 79%", "outcome": "Mortality 18%"},
    {"id": "PW-HIP", "name": "Hip Fracture — Gãy cổ xương đùi", "cases": 18, "compliance": 94.4,
     "kpi": "Mổ ≤48h: 17/18", "outcome": "30d mort 5.5%"},
    {"id": "PW-ERAS", "name": "ERAS — Phục hồi sớm đại tràng", "cases": 42, "compliance": 88.1,
     "kpi": "Xuất viện ≤5 ngày", "outcome": "SSI 2.4%"},
]

REGISTRIES = [
    {"name": "Đái tháo đường type 2", "icd": "E11.x", "count": 5042, "target": "HbA1c <7%", "achieved": 62},
    {"name": "Tăng huyết áp", "icd": "I10-I13", "count": 8124, "target": "HA <140/90", "achieved": 71},
    {"name": "Suy tim", "icd": "I50.x", "count": 812, "target": "NT-proBNP giảm", "achieved": 58},
    {"name": "COPD", "icd": "J44.x", "count": 1186, "target": "FEV1 ổn định", "achieved": 64},
    {"name": "Bệnh thận mạn", "icd": "CKD", "count": 1487, "target": "eGFR ổn định", "achieved": 54},
    {"name": "Ung thư theo dõi", "icd": "C.xx", "count": 634, "target": "Tái khám đúng hạn", "achieved": 78},
    {"name": "Thai phụ nguy cơ cao", "icd": "O", "count": 203, "target": "Theo dõi thai", "achieved": 89},
    {"name": "Sau đột quỵ", "icd": "I63.x", "count": 298, "target": "Tái khám 6 tháng", "achieved": 72},
]
