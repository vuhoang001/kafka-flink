# M10 · Chất lượng & An toàn Bệnh nhân — dữ liệu mẫu

KPIS = [
    {"label": "83 tiêu chí tổng điểm", "value": "4.2/5", "trend": "▲ 0.2 quý trước", "status": "success"},
    {"label": "Tự động 60/83", "value": 72, "unit": "%", "trend": "23 nhập structured", "status": "info"},
    {"label": "Sự cố y khoa tháng", "value": 3, "trend": "SAC 1:0 · SAC 2:1 · SAC 3:2", "status": "warning"},
    {"label": "HAI Rate", "value": 4.1, "unit": "/1000", "trend": "<5 WHO", "status": "success"},
]

BYT_CRITERIA = [
    {"code": "C1.1", "name": "An toàn hành lang", "score": 3.0},
    {"code": "C2.3", "name": "Biển báo phòng", "score": 3.5},
    {"code": "C3.1", "name": "Giường bệnh", "score": 4.2},
    {"code": "D2.1", "name": "Hồ sơ bệnh án", "score": 4.6},
    {"code": "E1.1", "name": "An toàn phẫu thuật", "score": 4.4},
    {"code": "F2.1", "name": "Kiểm soát nhiễm", "score": 4.0},
]

HAI_METRICS = [
    {"metric": "VAP /1000 vent-days", "value": 2.1, "ok": True},
    {"metric": "CLABSI /1000 line-days", "value": 1.5, "ok": True},
    {"metric": "CAUTI /1000 cath-days", "value": 2.8, "ok": False},
    {"metric": "SSI rate phẫu thuật", "value": "1.8%", "ok": True},
    {"metric": "Tuân thủ rửa tay", "value": "82%", "ok": True},
]

HAI_NOTE = "AMR cluster alert: 3 ca MRSA tuần này Khoa Ngoại — đang điều tra"

INCIDENTS = [
    {"code": "IR-26-0041", "type": "Sự cố", "sac": "SAC 2",
     "description": "Kê đơn quá liều paracetamol", "dept": "Nội TH",
     "rca_status": "RCA đang thực hiện", "deadline": "25/04"},
    {"code": "IR-26-0040", "type": "Near-miss", "sac": None,
     "description": "Nhầm BN do không confirm tên tuổi", "dept": "Ngoại",
     "rca_status": "Closed + share lesson", "deadline": "Done"},
    {"code": "IR-26-0039", "type": "Near-miss", "sac": None,
     "description": "Suýt phát thuốc sai cho BN nhi", "dept": "Nhi",
     "rca_status": "Closed", "deadline": "Done"},
    {"code": "IR-26-0038", "type": "Sự cố", "sac": "SAC 3",
     "description": "Té ngã trong WC — gãy cổ xương đùi", "dept": "Nội TH",
     "rca_status": "RCA hoàn thành, hành động", "deadline": "30/04"},
]
