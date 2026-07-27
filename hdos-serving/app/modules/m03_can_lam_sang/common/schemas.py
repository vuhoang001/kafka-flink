"""Pydantic models DÙNG CHUNG giữa nhiều nghiệp vụ m03.

Chỉ đặt ở đây những model bị CHIA SẺ (KpiCard dùng cho cả /lab/kpis,
/radiology/kpis lẫn /ai/kpis). Model riêng của một nghiệp vụ đặt trong
`features/<ten>/schemas.py`.
"""

from pydantic import BaseModel, ConfigDict


class ApiModel(BaseModel):
    """Base: giữ trường phụ (extra) để không cắt dữ liệu repo trả kèm."""

    model_config = ConfigDict(extra="allow")


class KpiCard(ApiModel):
    label: str
    # Mock có card số nguyên (284) lẫn số thực (1.4, 92.4); cho phép str để card
    # ghép chuỗi trong tương lai không làm vỡ response_model.
    value: int | float | str = 0
    trend: str | None = None
    status: str | None = None
    unit: str | None = None
