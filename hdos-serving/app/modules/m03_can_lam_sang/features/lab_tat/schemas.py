"""Contract /lab/tat (riêng nghiệp vụ này)."""

from ...common.schemas import ApiModel


class TatByGroup(ApiModel):
    """TAT thực tế so với chuẩn, theo từng NHÓM xét nghiệm tại ngày báo cáo."""

    ten_nhom_xn: str                          # Huyết học / Sinh hóa / Vi sinh
    tat_thuc_te_phut: int | None = None       # avg(t_lay_mau → t_tra_kq)
    tat_tieu_chuan_phut: int | None = None    # dim_nhom_xn.tat_tieu_chuan_phut
    so_ca: int | None = None                  # số ca góp vào trung bình
    # None = nhóm chưa khai ngưỡng chuẩn, KHÔNG phải "đạt". FE phải hiện trung tính.
    ok: bool | None = None
