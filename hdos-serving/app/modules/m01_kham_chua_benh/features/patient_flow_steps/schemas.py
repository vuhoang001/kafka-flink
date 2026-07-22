"""Contract /patient-flow-steps — phân bố lượt khám theo BƯỚC hiện tại của quy trình
(có thêm chiều trạng thái khám)."""

from ...common.schemas import ApiModel


class PatientFlowStep(ApiModel):
    trang_thai_kham_id: int | None = None  # nhóm theo trạng thái khám (1/2/3), null nếu thiếu
    buoc: str                              # nhãn bước, có tiền tố số để sắp thứ tự ("2. Đang khám")
    so_luot: int = 0                       # số lượt của cặp (trạng thái × bước)
    ty_le_pct: float | None = None         # % trên tổng
