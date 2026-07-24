"""Business logic /kpis.

Card[0] "BOR toàn viện" + card[1] "Giường đang dùng" tính THẲNG từ silver luồng
ingest (giường M02 ta seed) — xem KpisRepository.hospital_bor(). Card[3] "Dự báo
xuất viện" vẫn rơi về LOS thật của gold khi có; card[2] Sepsis giữ mock (HIS không
chấm NEWS2). Hai card sau CHƯA có nguồn silver nên để nguyên như trước.

Thứ tự card là HỢP ĐỒNG: FE khớp drill-down theo NHÃN card, nên đổi nhãn ở đây
thì phải đổi `*_KPI_KEY` trong `inpatient.constants.ts` — nếu không mũi tên trên
tile sẽ im lặng ngừng mở drawer.
"""

from ...common.status import bor_status, los_status
from ... import data
from .repository import KpisRepository


class KpisService:
    def __init__(self, repo: KpisRepository):
        self.repo = repo

    def kpis(self) -> list[dict]:
        cards = [dict(c) for c in data.KPIS]

        # BOR toàn viện + Giường đang dùng ← silver ingest.
        bor = self.repo.hospital_bor()
        if bor and bor.get("tong_so_giuong"):
            # bor_pct về từ Trino là DECIMAL → chuỗi '65.6'; ép float để so ngưỡng
            # (bor_status dùng phép so sánh số) và để card hiện số, không phải chuỗi.
            pct = float(bor["bor_pct"]) if bor.get("bor_pct") is not None else None
            if pct is not None:
                cards[0] = {**cards[0], "value": pct, "status": bor_status(pct)}
            cards[1] = {**cards[1],
                        "value": f"{bor['giuong_dang_su_dung']}/{bor['tong_so_giuong']}",
                        "trend": f"{bor['so_giuong_kha_dung']} trống"}

        # ── ĐÃ ẨN card[2] "Sepsis Alert NEWS2≥5" (mock) và card[3] "LOS trung bình"
        # (gold) theo yêu cầu. Bỏ comment khối dưới + đổi return thành `cards` để
        # hiện lại.
        # los = self.repo.los_noi_tru()
        # if los is not None:
        #     cards[3] = {"label": "LOS trung bình", "value": los, "unit": "ngày",
        #                 "trend": "khoa nội trú · gold mart", "status": los_status(los)}

        # Chỉ trả 2 card đầu: BOR toàn viện · Giường đang dùng.
        return cards[:2]
