"""Contract /inpatients — drill-down của tile "BN nội trú" (spec 5–6)."""

from pydantic import Field

from ...common.schemas import ApiModel, Page


class InpatientRow(ApiModel):
    # GRAIN = 1 ĐỢT ĐIỀU TRỊ, không phải 1 bệnh nhân: cùng `ma_benh_nhan` có thể
    # ra nhiều dòng. `luot_dieu_tri_id` là khoá duy nhất và là `rowKey` phía FE.
    # CAST sang varchar vì id của simulator vượt 2^53 — qua JSON vào JavaScript sẽ
    # mất chính xác nếu để số.
    luot_dieu_tri_id: str
    ma_benh_nhan: str
    ten_benh_nhan: str
    ten_phong_ban: str
    ma_bac_si_dt: str | None = None
    # Tên bác sĩ điều trị (từ `dim_nhan_vien`). None khi mã không khớp dim — FE rơi
    # về `ma_bac_si_dt` chứ không hiện trống, để vẫn còn định danh nào đó tra được.
    ten_bac_si_dt: str | None = None
    ma_giuong_benh: str | None = None
    time_nhap_vien_dt: str | None = None   # ISO-8601
    so_ngay_dt: int = 0                    # số ngày nằm tới hiện tại
    is_nguy_kich: bool = False
    # Giường của đợt này CÓ đang mở một sự kiện giường không. False = bệnh nhân
    # nội trú nhưng CHƯA ĐƯỢC GÁN GIƯỜNG — chính là phần chênh giữa card này và
    # biểu đồ công suất giường. Đưa ra để người xem thấy được chỗ chênh đó.
    co_giuong: bool = True


class InpatientsPage(Page):
    items: list[InpatientRow] = Field(default_factory=list)
    # ── Tổng hợp KHÔNG theo filter (khớp tile vừa bấm) ──────────────────────
    tong_noi_tru: int = 0        # số BN nội trú đang điều trị = giá trị trên tile
    nhap_vien_hom_nay: int = 0   # sub chỉ số của tile (spec 6)
    tong_giuong: int = 0
    giuong_dang_dung: int = 0
    # tong_noi_tru - giuong_dang_dung = số BN chưa được gán giường.
    chua_co_giuong: int = 0
    nguon: str = "silver"
