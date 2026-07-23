"""Ngưỡng & phân loại status cho các metric nội trú — dùng chung nhiều nghiệp vụ.

Khác m01 (chờ khám: càng cao càng xấu) ở chỗ BOR có ngưỡng HAI ĐẦU: thấp quá là
lãng phí giường, cao quá là quá tải. Mục tiêu 75–85% là con số ghi trên card KPI
"BOR toàn viện", giữ ở đây để card và drawer không lệch nhau.
"""

# BOR mục tiêu (%). Dưới cận dưới = giường trống nhiều; trên cận trên = quá tải.
BOR_TARGET_MIN = 75
BOR_TARGET_MAX = 85

# NEWS2: ≥5 là ngưỡng cảnh báo sepsis (khớp nhãn card "Sepsis Alert NEWS2≥5"),
# ≥7 là nguy kịch — cùng ngưỡng FE tô màu (NEWS2_WARNING / NEWS2_CRITICAL).
NEWS2_WARNING = 5
NEWS2_CRITICAL = 7

# LOS (ngày) toàn viện: dài hơn ngưỡng là dấu hiệu ứ đọng giường.
LOS_WARNING_DAYS = 6
LOS_CRITICAL_DAYS = 9


def bor_status(bor: float | None) -> str:
    """BOR (%) → tone của CARD KPI. Giữ đúng quy tắc cũ của router m02 (vượt
    85% là cảnh báo, còn lại xanh) để card không đổi màu sau khi tách module."""
    if bor is None:
        return "info"
    return "warning" if bor > BOR_TARGET_MAX else "success"


def bor_row_status(bor: float | None) -> str:
    """BOR (%) → tone của MỘT DÒNG KHOA trong drawer.

    Thang mịn hơn card vì ở mức khoa hai đầu đều có ý nghĩa điều hành: ≥95% là
    hết giường thật (phải kê thêm / chuyển khoa), còn dưới mục tiêu là giường
    trống — đáng biết nhưng không nguy hiểm nên chỉ 'info'.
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


def news2_status(score: int | None) -> str:
    """Điểm NEWS2 → tone. Dùng cho cả card Sepsis lẫn từng dòng bệnh nhân."""
    if score is None:
        return "info"
    if score >= NEWS2_CRITICAL:
        return "critical"
    if score >= NEWS2_WARNING:
        return "warning"
    return "info"


def los_status(days: float | None) -> str:
    """LOS trung bình (ngày) → tone."""
    if days is None:
        return "info"
    if days >= LOS_CRITICAL_DAYS:
        return "critical"
    if days > LOS_WARNING_DAYS:
        return "warning"
    return "info"
