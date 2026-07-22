"""Ngưỡng & phân loại status cho các metric thời gian chờ — dùng chung nhiều nghiệp vụ."""

# Ngưỡng (cảnh báo, nguy) theo phút.
NGUONG = {"cho_kham_tb": (15, 30), "cho_max": (60, 120)}


def status(key: str, value: float) -> str:
    canh_bao, nguy = NGUONG.get(key, (None, None))
    if canh_bao is None:
        return "info"
    if value >= nguy:
        return "critical"
    if value > canh_bao:
        return "warning"
    return "info"
