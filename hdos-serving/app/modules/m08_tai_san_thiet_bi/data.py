# M08 · Tài sản & Thiết bị Y tế — dữ liệu mẫu

KPIS = [
    {"label": "Tổng thiết bị", "value": 864, "trend": "Giá trị 182.000 triệu", "status": "info"},
    {"label": "MTBF trung bình", "value": 2184, "unit": "h", "trend": "▲ 8% năm trước", "status": "success"},
    {"label": "MTTR trung bình", "value": 18, "unit": "h", "trend": "<24h mục tiêu", "status": "success"},
    {"label": "PM quá hạn", "value": 8, "trend": "Cần lên lịch", "status": "warning"},
    {"label": "Equipment Availability", "value": 98.4, "unit": "%", "trend": "≥98%", "status": "info"},
]

LIFECYCLE = [
    {"stage": "Planning/CAPEX", "count": 12},
    {"stage": "Procurement", "count": 24},
    {"stage": "Commissioning", "count": 8},
    {"stage": "Operation", "count": 720},
    {"stage": "Maintenance", "count": 52},
    {"stage": "Disposal", "count": 48},
]

RTLS = [
    {"device": "Monitor Philips IntelliVue MX450", "location": "ICU-03", "state": "Đang dùng"},
    {"device": "Bơm tiêm điện BD-0142", "location": "NTH-15", "state": "Đang dùng"},
    {"device": "Máy thở Drager SN-2241", "location": "Kho tầng 2", "state": "Bảo trì"},
    {"device": "ECG 12 chuyển đạo", "location": "Xe ALS-07", "state": "Trên xe 115"},
]

MAINTENANCE_SCHEDULE = [
    {"device": "MRI 3T Siemens", "model": "Magnetom Vida", "dept": "CĐHA", "pm_date": "22/04",
     "pm_type": "Định kỳ 3 tháng", "technician": "KTV Vũ Phong", "status": "Đã lên lịch"},
    {"device": "CT 256 slice GE", "model": "Revolution CT", "dept": "CĐHA", "pm_date": "25/04",
     "pm_type": "Định kỳ 6 tháng", "technician": "Kỹ sư GE", "status": "Đang chuẩn bị"},
    {"device": "Máy gây mê Drager", "model": "Fabius GS", "dept": "GMHS", "pm_date": "18/04",
     "pm_type": "PM hàng tháng", "technician": "KTV Lê Minh", "status": "Quá hạn 2 ngày"},
    {"device": "Monitor Philips", "model": "IntelliVue MX700", "dept": "ICU", "pm_date": "28/04",
     "pm_type": "PM pin/cáp", "technician": "KTV Vũ Phong", "status": "Đã lên lịch"},
]
