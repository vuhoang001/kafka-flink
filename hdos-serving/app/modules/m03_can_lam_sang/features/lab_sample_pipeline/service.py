"""Business logic /lab/sample-pipeline.

PHỄU CÒN 4 BẬC, không phải 6 như bản mock. Spec đánh dấu No cho 2 bậc giữa:
  · "Đang vận chuyển" — mẫu đang trên đường từ khoa xuống Lab
  · "Đã nhận mẫu"     — Lab đã tiếp nhận
Lý do ghi trong spec: bệnh viện còn quản lý lấy mẫu THỦ CÔNG nên hai mốc này không
được ghi nhận ở đâu cả. Bịa chúng ra bằng cách chia đôi khoảng giữa hai bậc có thật
thì phễu vẫn "đẹp" nhưng điểm nghẽn hiện ra sẽ là điểm nghẽn tưởng tượng.

ĐÃ BỎ luôn panel phụ (tỷ lệ từ chối mẫu / vi phạm QC / delta check) — spec đánh dấu
No, chưa tìm thấy nguồn trên HIS EHC.

`tone`: bậc cuối cùng đang tồn ("Đang thực hiện") tô cảnh báo vì đó là hàng đang
nằm trong máy; ba bậc kia là mốc đã đi qua nên trung tính.
"""

from app.shared.trino_client import dmy

from .repository import SamplePipelineRepository

# (khoá, nhãn, tone) — thứ tự CHÍNH LÀ thứ tự phễu, đừng sắp lại ở FE.
BAC_PHEU = (
    ("chi_dinh", "Chỉ định xét nghiệm", "done"),
    ("da_lay_mau", "Đã lấy mẫu", "done"),
    ("dang_thuc_hien", "Đang thực hiện", "warning"),
    ("tra_ket_qua", "Trả kết quả", "done"),
)


class SamplePipelineService:
    def __init__(self, repo: SamplePipelineRepository):
        self.repo = repo

    def sample_pipeline(self) -> dict:
        row = self.repo.funnel()
        ngay = self.repo.ngay_bao_cao("fact_ket_qua_xn", "t_chi_dinh")
        if row is None:
            return {"stages": [], "ngay": ngay, "ngay_label": None}
        return {
            "stages": [
                {"key": key, "stage": nhan, "count": row.get(key) or 0, "tone": tone}
                for key, nhan, tone in BAC_PHEU
            ],
            "ngay": ngay,
            "ngay_label": f"ngày {dmy(ngay)}" if ngay else None,
        }
