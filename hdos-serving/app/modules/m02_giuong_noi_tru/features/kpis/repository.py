"""Truy vấn cho /kpis — cả 3 số thật (công suất giường, ngày census, LOS toàn
viện) đều là truy vấn NỀN nên đã nằm ở BaseNoiTruRepository; slice này không cần
thêm câu nào. Có class riêng để wiring vẫn đồng nhất với các nghiệp vụ khác và
để chỗ cắm query riêng khi /kpis cần thêm card."""

from ...common.repository import BaseNoiTruRepository


class KpisRepository(BaseNoiTruRepository):
    pass
