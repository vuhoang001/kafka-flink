"""Business logic /kpis — 4 card theo spec M04.

    [0] Số phòng mổ      (tổng, trend tách đang mổ / vệ sinh / sẵn sàng)
    [1] Ca mổ hôm nay    ("16/20" = đã thực hiện / tổng ca đã bắt đầu)
    [2] Tai biến         (số ca có mô tả tai biến <> "Không")
    [3] Tử vong          (số ca tử vong sau phẫu thuật)

ĐÃ BỎ 2 card của bản mock, đúng theo spec đánh dấu No:
  · "OR Utilization" — chỉ tính được khi bệnh viện nhập liệu mổ theo thời gian
    THỰC TẾ. Dữ liệu hiện có là mốc bắt đầu/kết thúc ghi lại sau, chia cho quỹ giờ
    phòng mổ sẽ ra một tỷ lệ trông rất chuẩn mà không đo cái gì cả.
  · "SSI rate (30D)" — nhiễm khuẩn vết mổ phần nhiều khởi phát SAU khi bệnh nhân
    đã xuất viện; bệnh nhân không báo lại thì HIS không bao giờ biết. Một con số
    1,8% ở đây chỉ là phần nổi, và nó sẽ được đọc như toàn bộ.

`status` để "info" cho cả 4 card — CÓ CHỦ Ý, cùng lý do đã ghi ở m03: tô
success/warning là một phán xét, mà ngưỡng để phán xét thì spec chưa chốt (kể cả
tỷ lệ tai biến: chuẩn <3% là con số tham khảo, chưa phải quy định áp cho BV này).
"""

from app.shared.song_song import nap_truoc
from app.shared.trino_client import dmy

from ...common.repository import TT_MAC_DINH
from .repository import OrKpisRepository

CHUA_DOC_DUOC = "chưa đọc được kho dữ liệu"

# Thứ tự hiện trên trend của card "Số phòng mổ". Theo đúng thứ tự spec viết
# (đang mổ / vệ sinh / sẵn sàng) — đọc từ trái sang là đi từ bận tới rảnh.
TT_HIEN_TREND = ("Đang mổ", "Vệ sinh", "Sẵn sàng")


class OrKpisService:
    def __init__(self, repo: OrKpisRepository):
        self.repo = repo

    def kpis(self) -> list[dict]:
        # 5 truy vấn độc lập nhau, nạp trước song song rồi các `_card_*` bên dưới
        # trúng cache — logic từng card giữ nguyên. `trang_thai_phong` nằm sau một
        # nhánh `if` nhưng nhánh đó chỉ tắt khi Trino lỗi, lúc đó cả endpoint đã
        # hỏng nên không có chuyện nạp thừa trong đường chạy bình thường.
        nap_truoc(
            self.repo.ngay_bao_cao,
            self.repo.so_phong_mo,
            self.repo.trang_thai_phong,
            self.repo.ca_mo_hom_nay,
            self.repo.tai_bien_tu_vong,
        )

        ngay = self.repo.ngay_bao_cao()
        moc = f"ngày {dmy(ngay)}" if ngay else None
        return [
            self._card_phong_mo(),
            self._card_ca_mo(moc),
            *self._cards_tai_bien_tu_vong(moc),
        ]

    def _card_phong_mo(self) -> dict:
        tong = self.repo.so_phong_mo()
        card = {"label": "Số phòng mổ", "value": 0, "status": "info"}
        if tong is None:
            return {**card, "trend": CHUA_DOC_DUOC}

        rows = self.repo.trang_thai_phong()
        if rows is None:
            return {**card, "value": tong, "trend": CHUA_DOC_DUOC}

        # Phòng KHÔNG CÓ CA NÀO trong ngày báo cáo trả về `trang_thai = NULL`:
        # không có dòng fact nào để đọc trạng thái. Phải quy về `TT_MAC_DINH`
        # ĐÚNG NHƯ /operating-rooms đang làm (or_rooms/service.py), nếu không thì
        # nhóm NULL bị rơi khỏi chuỗi trend và tổng các nhóm KHÔNG bằng số phòng:
        # card từng hiện "8" kèm "đang mổ: 2 · vệ sinh: 2 · sẵn sàng: 2" (= 6),
        # trong khi bảng bên dưới đếm 4 phòng sẵn sàng. Hai widget cùng mô tả một
        # thứ mà lệch nhau thì cả hai đều mất tin cậy — đúng điều docstring của
        # `trang_thai_phong()` đã dặn phải tránh.
        theo_tt: dict[str, int] = {}
        for r in rows:
            ten = r["trang_thai"] or TT_MAC_DINH
            theo_tt[ten] = theo_tt.get(ten, 0) + (r["so_phong"] or 0)
        # Chỉ liệt kê trạng thái CÓ phòng — "Đang mổ:0 · Vệ sinh:0" chiếm chỗ mà
        # không nói gì (cùng quy ước với trend card mẫu XN của m03).
        chi_tiet = " · ".join(
            f"{ten.lower()}: {theo_tt[ten]}" for ten in TT_HIEN_TREND if theo_tt.get(ten))
        return {**card, "value": tong, "trend": chi_tiet or "chưa có ca mổ nào hôm nay"}

    def _card_ca_mo(self, moc: str | None) -> dict:
        row = self.repo.ca_mo_hom_nay()
        card = {"label": "Ca mổ hôm nay", "value": 0, "status": "info"}
        if row is None:
            return {**card, "trend": CHUA_DOC_DUOC}

        da, dang, tong = row["da_thuc_hien"] or 0, row["dang_mo"] or 0, row["tong_ca"] or 0
        if tong == 0:
            return {**card, "trend": f"chưa có ca mổ nào · {moc}" if moc else "chưa có dữ liệu"}
        # "16/20" — mẫu số là tổng ca ĐÃ BẮT ĐẦU, không phải tổng ca theo lịch
        # (HIS không có lịch mổ, xem repository). Nói thẳng trong trend để không ai
        # đọc thành tiến độ so với lịch.
        phan_trend = [f"{dang} đang mổ"] if dang else []
        if moc:
            phan_trend.append(moc)
        return {**card, "value": f"{da}/{tong}",
                "trend": " · ".join(phan_trend) or "đã xong hết"}

    def _cards_tai_bien_tu_vong(self, moc: str | None) -> list[dict]:
        row = self.repo.tai_bien_tu_vong()
        mau = [("Tai biến", "tai_bien"), ("Tử vong", "tu_vong")]
        if row is None:
            return [{"label": nhan, "value": 0, "status": "info", "trend": CHUA_DOC_DUOC}
                    for nhan, _ in mau]

        tong = row["tong_ca"] or 0
        cards = []
        for nhan, khoa in mau:
            so = row[khoa] or 0
            # Tỷ lệ chỉ có nghĩa khi có mẫu số; 1/1 ca = 100% là con số vô nghĩa
            # trên một ngày có đúng một ca mổ, nên chỉ hiện tỷ lệ khi có ca.
            ty_le = f"{so / tong * 100:.1f}% ca mổ" if tong and so else None
            phan = [p for p in (ty_le, moc) if p]
            cards.append({"label": nhan, "value": so, "status": "info",
                          "trend": " · ".join(phan) if phan else "chưa có dữ liệu"})
        return cards
