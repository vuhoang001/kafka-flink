"""Các endpoint dashboard KHÔNG nằm trong spec màn mới — giữ nguyên, chỉ dồn về đây.

Vì sao còn tồn tại: spec đánh Display = No cho "Cảnh báo active" (8), "Xe 115 hoạt
động" (9) và biểu đồ "Cảnh báo kích hoạt" (14), nên chúng bị cắt khỏi MÀN HÌNH. Cắt
khỏi màn hình không có nghĩa là xoá endpoint — /alerts, /ems, /patient-flow vẫn có
consumer khác và xoá đi là làm vỡ họ để đổi lấy đúng 0 lợi ích.

Cả 5 endpoint ở đây đều trả MOCK thuần: không nghiệp vụ nào trong luồng ingest nạp
cảnh báo, xe cấp cứu, clinical pathway hay population registry. Đó là lý do chúng
không được lên thành slice riêng — một slice router/service/repository/schemas cho
một hằng số trong `data.py` là vỏ rỗng.

/patient-flow ĐÃ ĐƯỢC THAY THẾ bởi /care-status (spec 15–22): cùng ý nghĩa (bệnh
nhân đang ở đâu trong luồng khám) nhưng /care-status đọc số thật từ
`fact_kham_chua_benh` và có đủ 7 trạng thái thay vì 6 chặng mock. Front-end đã
chuyển sang /care-status; endpoint này giữ cho consumer cũ.

/revenue của bản cũ ĐÃ BỎ: /revenue-breakdown thay thế hoàn toàn (cùng nguồn mart,
thêm cờ `nguon` và số tiền tuyệt đối). Giữ cả hai là giữ hai con số doanh thu có
thể trôi khác nhau — đúng chuyện `m10` đã ghi lại khi bỏ /surgery-safety.
"""

from fastapi import APIRouter

from app.shared import data as shared

from ... import data

router = APIRouter()


@router.get("/alerts")
def alerts():
    """Cảnh báo đang kích hoạt (top 4). Mock — spec Display = No."""
    return shared.ALERTS[:4]


@router.get("/patient-flow", deprecated=True)
def patient_flow():
    """Dòng bệnh nhân hôm nay (mock). Đã thay bởi /care-status — xem docstring module."""
    return {"stages": data.PATIENT_FLOW, "avg_tat_minutes": 23, "refresh": "5 phút"}


@router.get("/ems")
def ems():
    """Tóm tắt xe cấp cứu 115 (top 4). Mock — spec Display = No."""
    return shared.EMS_VEHICLES[:4]


@router.get("/pathways")
def pathways():
    """Clinical Pathway compliance (top 4). Mock."""
    return shared.PATHWAYS[:4]


@router.get("/population-health")
def population_health():
    """Population Health registry (top 5). Mock."""
    return shared.REGISTRIES[:5]
