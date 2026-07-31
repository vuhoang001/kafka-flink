"""Contract /staff — 7 khoá bắt buộc của hợp đồng FE + các trường bổ sung.

Bảy trường đầu KHÔNG ĐƯỢC ĐỔI TÊN và KHÔNG ĐƯỢC LÀ None: chúng khớp 1-1 với
`staffResponseSchema` bên `hdos-v3`, nơi khai `z.number()` / `z.string().min(1)`
chứ không phải `.nullable()`. Xem docstring của `service.py`.
"""

from ...common.schemas import ApiModel


class StaffRow(ApiModel):
    # ── Hợp đồng FE (bắt buộc, không null) ──
    name: str
    title: str
    dept: str
    kpi: float
    cert_expiry: str                         # 'YYYY-MM' hoặc '—'
    status: str                              # ON | OFF | LEAVE
    cme_hours: int

    # ── Bổ sung: thứ hợp đồng cũ không diễn đạt được ──
    ma_nhan_vien: str | None = None
    ma_phong_ban: str | None = None
    co_kpi: bool | None = None               # False = chưa chấm kỳ này (khác 0%)
    co_cme: bool | None = None
    kpi_muc_tieu: float | None = None
    kpi_dat_muc_tieu: bool | None = None
    thang_kpi: int | None = None             # YYYYMM — kỳ của cột KPI
    cme_dinh_muc: int | None = None
    cme_phan_tram: float | None = None
    cme_tone: str | None = None
    trang_thai_label: str | None = None      # trạng thái THẬT (1 trong 10)
    cchn_ngay_het_han: str | None = None
    cchn_so_ngay_con_lai: int | None = None  # ÂM = quá hạn
    cchn_trang_thai: str | None = None
    cchn_tone: str | None = None
