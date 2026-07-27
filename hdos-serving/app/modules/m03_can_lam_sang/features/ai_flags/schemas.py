"""Contract /ai/flags (riêng nghiệp vụ này)."""

from ...common.schemas import ApiModel


class AiFlag(ApiModel):
    """Một phim được mô hình AI đánh dấu, cần bác sĩ đọc sớm."""

    accession: str
    patient: str
    modality: str
    finding: str
    confidence: int      # %, độ tin cậy của mô hình
    priority: str        # KHẨN / Cao
