"""Contract /visits — drill-down của tile "Lượt khám hôm nay" (spec 1–2)."""

from pydantic import Field

from ...common.schemas import ApiModel, Page


class VisitRow(ApiModel):
    # GRAIN = 1 LƯỢT KHÁM. `so_kham_benh_id` là khoá duy nhất của dòng và là
    # `rowKey` phía FE — KHÔNG dùng `ma_benh_nhan`: một bệnh nhân khám nhiều lượt
    # trong ngày thì các dòng trùng key, React cảnh báo và danh tính dòng vỡ mỗi
    # lần đổi filter (đúng bẫy đã ghi ở `m02/features/inpatients/schemas.py`).
    so_kham_benh_id: str
    ma_benh_nhan: str
    ten_benh_nhan: str
    ten_phong_ban: str
    ma_nhan_vien: str | None = None
    trang_thai_kham: str
    trang_thai_xn: str
    trang_thai_thanh_toan: str
    time_dang_ky_kham: str | None = None   # ISO-8601
    time_bat_dau_kham: str | None = None   # ISO-8601, NULL nếu chưa vào khám
    cho_phut: int | None = None            # phút chờ tới lúc vào khám / tới hiện tại
    is_ca_cap_cuu: bool = False


class VisitsPage(Page):
    items: list[VisitRow] = Field(default_factory=list)
    # ── Tổng hợp KHÔNG theo filter ──────────────────────────────────────────
    # Người dùng mở drawer từ tile "Lượt khám hôm nay: 46", nên các số này phải
    # là 46 kể cả khi họ đang lọc còn một dòng. Cùng nguyên tắc với
    # `m02/features/bor_by_department` và `DrillDownSummary` phía FE.
    tong_luot: int = 0
    tong_luot_hom_qua: int = 0     # cùng thời điểm hôm qua (nền của % tăng)
    ty_le_tang_pct: float | None = None
    ngay: str | None = None
    nguon: str = "silver"
