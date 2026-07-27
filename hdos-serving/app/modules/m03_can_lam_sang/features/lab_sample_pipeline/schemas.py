"""Contract /lab/sample-pipeline (riêng nghiệp vụ này)."""

from pydantic import Field

from ...common.schemas import ApiModel


class SampleStage(ApiModel):
    key: str                      # chi_dinh / da_lay_mau / dang_thuc_hien / tra_ket_qua
    stage: str                    # nhãn hiển thị
    count: int = 0
    tone: str                     # done / warning


class SamplePipeline(ApiModel):
    """Phễu 4 bậc (spec bỏ 2 bậc vận chuyển/nhận mẫu — xem service).

    Không còn 4 chỉ số chất lượng (rejection/QC/delta check) của bản mock: spec
    đánh dấu No, chưa có nguồn trên HIS.
    """

    stages: list[SampleStage] = Field(default_factory=list)
    ngay: str | None = None         # ngày báo cáo, ISO
    ngay_label: str | None = None   # "ngày 27/07" — FE hiện thẳng, khỏi tự định dạng
