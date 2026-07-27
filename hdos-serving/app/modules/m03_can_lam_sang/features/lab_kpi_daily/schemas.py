"""Contract /lab/kpi-daily (riêng nghiệp vụ này)."""

from ...common.schemas import ApiModel


class LabKpiDaily(ApiModel):
    # `date_key` là cột của mart partner, ta không dựng nên không chắc kiểu: nếu là
    # DATE thì `trino_client._jsonify` đã đổi sang chuỗi ISO ('2026-06-26'), nếu
    # partner lưu số YYYYMMDD thì về nguyên int. Nhận CẢ HAI để một lần đổi kiểu
    # bên họ không làm endpoint ném 500 — trước đây endpoint này không có
    # response_model nên kiểu gì cũng lọt.
    date_key: str | int
    so_xet_nghiem: int | None = None
    # NULL ở phần lớn dòng: chỉ số ít bản ghi có testdate sạch mới tính được TAT.
    tat_phut_tb: float | int | None = None
