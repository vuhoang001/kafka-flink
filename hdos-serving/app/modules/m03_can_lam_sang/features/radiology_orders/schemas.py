"""Contract /radiology/orders (riêng nghiệp vụ này)."""

from ...common.schemas import ApiModel


class ImagingOrder(ApiModel):
    """Một ca CĐHA đang trong quy trình (chưa trả kết quả) tại ngày báo cáo."""

    id: str                              # id_cdha (rowKey phía FE)
    accession_number: str | None = None  # Accession DICOM — để tra trên PACS
    ma_benh_nhan: str
    ten_benh_nhan: str
    ten_nhom_dv_cdha: str                # CT / MRI / X-quang
    ten_dv_cdha: str                     # vd CT sọ não không cản quang
    ten_trang_thai: str                  # Đã chỉ định / Đang thực hiện
    bs_doc: str                          # dim_nhan_vien, vai_tro = 'BS đọc'
    t_chi_dinh: str | None = None        # ISO datetime
