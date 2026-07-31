"""Quy tắc TRẠNG THÁI / TÔ MÀU của m09 — một chỗ duy nhất.

Gom vào đây vì cùng một ngưỡng được dùng ở NHIỀU nghiệp vụ: ngưỡng 90 ngày xuất
hiện ở cả thẻ KPI lẫn tab Credentialing, ngưỡng CME xuất hiện ở cả cột "CME
(giờ/60)" của bảng giám sát lẫn tab CME progress. Hai bản sao của một ngưỡng thì
sớm muộn trôi, và lúc đó thẻ tô vàng còn bảng bên dưới tô xanh cho cùng một người.
"""

from .repository import CME_NGUONG_DO, CME_NGUONG_XANH, NGUONG_CANH_BAO_NGAY

# Nhãn trạng thái chứng chỉ, ĐÚNG CHỮ spec dùng ở cột "Trạng thái" của tab
# Credentialing. Đặt thành hằng để service và test không gõ lại chuỗi.
CON_HAN, SAP_HET_HAN, QUA_HAN = "Còn hạn", "Sắp hết hạn", "Quá hạn"
VO_THOI_HAN = "Vô thời hạn"
DA_THU_HOI = "Đã thu hồi"


def trang_thai_chung_chi(so_ngay_con_lai, con_hieu_luc=True) -> tuple[str, str]:
    """(nhãn, tone) của một chứng chỉ theo spec.

        >= 90 ngày  → Còn hạn      (Normal / success)
        0 .. 89     → Sắp hết hạn  (Vàng   / warning)
        < 0         → Quá hạn      (Đỏ     / critical)

    HAI NHÁNH SPEC KHÔNG NÓI, nhưng dữ liệu có và phải xử lý tường minh:

    * `so_ngay_con_lai is None` (ngay_het_han NULL) = VÔ THỜI HẠN. Không phải quá
      hạn — vài loại chứng chỉ không có hạn. Rơi vào nhánh "< 0" là báo đỏ vĩnh
      viễn một tờ giấy không bao giờ cần gia hạn.
    * `co_con_hieu_luc = false` = ĐÃ THU HỒI / ĐÌNH CHỈ. Thắng mọi phép so ngày:
      một chứng chỉ bị thu hồi mà còn hạn tới 2030 vẫn là không dùng được, và hiện
      "Còn hạn" cho nó là nói sai về tư cách hành nghề của người đó.
    """
    if not con_hieu_luc:
        return DA_THU_HOI, "critical"
    if so_ngay_con_lai is None:
        return VO_THOI_HAN, "info"
    if so_ngay_con_lai < 0:
        return QUA_HAN, "critical"
    if so_ngay_con_lai < NGUONG_CANH_BAO_NGAY:
        return SAP_HET_HAN, "warning"
    return CON_HAN, "success"


def phan_tram_cme(so_gio, dinh_muc) -> float | None:
    """% hoàn thành CME = giờ tích luỹ / định mức × 100.

    ĐỌC ĐỊNH MỨC TỪ DỮ LIỆU, không hardcode: spec tự mâu thuẫn về con số này (60
    giờ ở bảng tổng quan · 48 giờ/2 năm theo TT 22/2013/TT-BYT ở phần fact · "5
    năm" ở tab CME progress). Xem docstring `FactCmeTichLuy`.

    Trả None khi thiếu dữ liệu hoặc định mức <= 0 — KHÔNG trả 0. 0% là khẳng định
    "người này chưa học giờ nào", còn thiếu dữ liệu là "không biết", và trên bảng
    hai thứ đó phải trông khác nhau.
    """
    if so_gio is None or not dinh_muc:
        return None
    return round(float(so_gio) / float(dinh_muc) * 100, 1)


def tone_cme(pct) -> str:
    """Ngưỡng màu CME theo spec: đỏ < 50% · vàng 50–99% · xanh >= 100%."""
    if pct is None:
        return "info"
    if pct < CME_NGUONG_DO:
        return "critical"
    if pct < CME_NGUONG_XANH:
        return "warning"
    return "success"


def gap_analysis(pct, so_gio, dinh_muc) -> str:
    """Cột "GAP Analysis" — spec chỉ ghi "đánh giá sơ bộ dựa theo % CME hiện tại".

    ⚠️ SPEC TRỎ SANG MỘT SHEET KHÔNG CÓ TRONG TAY ("Rules Cảnh báo CME chi tiết").
    Ở đây dùng đúng những gì spec CÓ nói: ba ngưỡng màu 50/100 và phép trừ ra số
    giờ còn thiếu. Nói bằng SỐ GIỜ CÒN THIẾU chứ không bằng lời khuyên chung chung
    ("cần cải thiện") — người đọc cột này cần biết phải học thêm bao nhiêu giờ,
    và số đó suy được từ dữ liệu đang có.

    Khi có sheet rules thật thì thay hàm này, KHÔNG rải thêm ngưỡng ra service.
    """
    if pct is None:
        return "Chưa có dữ liệu CME"
    thieu = max(0, int(dinh_muc or 0) - int(so_gio or 0))
    if pct >= CME_NGUONG_XANH:
        return "Đã hoàn thành định mức"
    if pct >= CME_NGUONG_DO:
        return f"Còn thiếu {thieu} giờ — theo dõi tới cuối chu kỳ"
    return f"Còn thiếu {thieu} giờ — cần bố trí đào tạo ngay"


# ── Trạng thái làm việc → mã ON / OFF / LEAVE của front-end ──────────────────
#
# HỢP ĐỒNG VỚI FE ĐÃ CÓ SẴN: `staffWireStatusSchema = z.enum(['ON','OFF','LEAVE'])`
# trong `hdos-v3/src/features/hr/schemas/hr.schema.ts`. Dim của ta có 10 trạng
# thái, nên phải gộp — và chỗ gộp phải là ĐÂY, không phải trong SQL: gộp trong SQL
# thì bảng chi tiết mất luôn trạng thái thật ("Thai sản" thành "LEAVE") và không
# lấy lại được.
#
# `OFF` chỉ dành cho "Off ca" — hết ca trực là trạng thái BÌNH THƯỜNG của lịch,
# không phải nghỉ việc. Gộp nó vào LEAVE là thổi phồng tỷ lệ nghỉ.
TRANG_THAI_OFF_CA = "TT06"


def ma_trang_thai_fe(ma_trang_thai, la_vang_mat) -> str:
    """10 trạng thái của dim → 3 mã ON/OFF/LEAVE mà FE đang parse.

    Đọc `la_vang_mat` của dim thay vì so danh sách mã ở đây: thêm một trạng thái
    vắng mặt mới thì chỉ cần khai cờ trong dim, không phải sửa code (xem
    `dim_trang_thai_lam_viec`).
    """
    if la_vang_mat:
        return "LEAVE"
    if ma_trang_thai == TRANG_THAI_OFF_CA:
        return "OFF"
    return "ON"
