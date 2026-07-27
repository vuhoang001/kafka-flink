"""Contract /lab/critical-values (riêng nghiệp vụ này)."""

from ...common.schemas import ApiModel


class CriticalValue(ApiModel):
    """Một kết quả XN vượt ngưỡng nguy kịch, đã trả trong ngày báo cáo.

    Không còn `ack_status` / `severity` như bản mock: spec đánh dấu No (HIS không
    lưu mốc bác sĩ xác nhận). Mọi dòng ở đây đều là nguy kịch — `is_critical` đã
    lọc rồi — nên một cột "mức độ" cũng không còn phân biệt được gì.
    """

    id: str                       # id_kq_xn (rowKey phía FE)
    ma_benh_nhan: str
    ten_benh_nhan: str
    ten_xn: str
    ket_qua: str                  # giá trị + đơn vị, đã ghép sẵn
    reference: str                # khoảng tham chiếu bình thường
    critical: str                 # khoảng nguy kịch (rộng hơn reference)
    bs_dieu_tri: str
    t_tra_kq: str | None = None   # ISO datetime, để FE hiện giờ trả kết quả
