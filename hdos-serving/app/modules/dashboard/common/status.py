"""Ngưỡng & phân loại status cho các metric của Executive Dashboard.

Ba loại metric, ba kiểu ngưỡng khác nhau:

* BOR — ngưỡng HAI ĐẦU (thấp là lãng phí giường, cao là quá tải). Giữ ĐÚNG con số
  của `m02/common/status.py` để tile "BOR toàn viện" trên dashboard không đổi màu
  khi người dùng bấm sang màn M02 xem cùng chỉ số đó.
* Tỷ lệ đạt kế hoạch doanh thu — càng cao càng tốt, một đầu.
* Tăng trưởng so hôm qua — dấu quan trọng hơn độ lớn: âm là tín hiệu cần xem.
"""

# BOR mục tiêu (%) — đồng bộ với m02/common/status.py.
BOR_TARGET_MIN = 75
BOR_TARGET_MAX = 85

# Tỷ lệ đạt kế hoạch doanh thu (%) tại thời điểm xem. Dưới 60% là hụt rõ rệt.
PLAN_WARNING_PCT = 80
PLAN_CRITICAL_PCT = 60


def bor_status(bor: float | None) -> str:
    """BOR (%) → tone của CARD KPI. Cùng quy tắc với card "BOR toàn viện" của M02."""
    if bor is None:
        return "info"
    return "warning" if bor > BOR_TARGET_MAX else "success"


def bor_row_status(bor: float | None) -> str:
    """BOR (%) → tone của MỘT DÒNG KHOA trong biểu đồ công suất giường.

    Thang mịn hơn card vì ở mức khoa hai đầu đều có ý nghĩa điều hành: ≥95% là hết
    giường thật (phải kê thêm / chuyển khoa), còn dưới mục tiêu là giường trống —
    đáng biết nhưng không nguy hiểm nên chỉ 'info'. Khớp `m02.common.status`.
    """
    if bor is None:
        return "info"
    if bor >= 95:
        return "critical"
    if bor > BOR_TARGET_MAX:
        return "warning"
    if bor < BOR_TARGET_MIN:
        return "info"
    return "success"


def plan_status(pct: float | None) -> str:
    """Tỷ lệ % doanh thu / kế hoạch ngày → tone. Đạt kế hoạch là xanh."""
    if pct is None:
        return "info"
    if pct < PLAN_CRITICAL_PCT:
        return "critical"
    if pct < PLAN_WARNING_PCT:
        return "warning"
    return "success"


def growth_status(pct: float | None) -> str:
    """Tăng trưởng (%) so cùng thời điểm hôm qua → tone.

    Chỉ xét DẤU: giảm so hôm qua là điều người xem cần chú ý, còn giảm 3% hay 30%
    thì con số ngay bên cạnh đã nói. Không có nền so sánh (hôm qua = 0) → 'info',
    không phải 'success': không biết thì đừng tô xanh.
    """
    if pct is None:
        return "info"
    return "success" if pct >= 0 else "warning"
