"""Contract /patient-flow-steps — phân bố lượt khám theo BƯỚC hiện tại của quy trình."""

from ...common.schemas import ApiModel


class PatientFlowStep(ApiModel):
    buoc: str                       # nhãn bước, có tiền tố số để sắp thứ tự ("2. Đang khám")
    so_luot: int = 0                # số lượt đang dừng ở bước này
    ty_le_pct: float | None = None  # % trên tổng
