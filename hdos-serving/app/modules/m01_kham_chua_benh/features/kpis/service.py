"""Business logic /kpis — dựng 4 card + status; rơi về mock khi silver trống."""

from app.shared.song_song import nap_truoc

from ... import data
from ...common.status import status
from .repository import KpisRepository


class KpisService:
    def __init__(self, repo: KpisRepository):
        self.repo = repo

    def kpis(self) -> list[dict]:
        # 4 card = 4 truy vấn độc lập, câu nào cũng chạy dù nhánh `if` bên dưới có
        # ra sao. Nạp trước song song để 4 đoạn phía dưới trúng cache — logic giữ
        # nguyên. Xem `app/shared/song_song.py`.
        nap_truoc(
            self.repo.count_visits_today,
            self.repo.wait_avg_today,
            self.repo.count_emergency_today,
            self.repo.max_wait_today,
        )

        cards: list[dict] = []

        rows = self.repo.count_visits_today()
        if rows:
            v = rows[0]["tong_luot_kham"] or 0
            cards.append({"label": "Tổng lượt khám", "value": round(v),
                          "trend": "hôm nay", "status": status("tong_luot_kham", v)})

        rows = self.repo.wait_avg_today()
        if rows:
            tong_luot = rows[0]["tong_luot"] or 0
            tong_cho = rows[0]["tong_cho"] or 0
            cho_tb = tong_cho / tong_luot if tong_luot else 0
            cards.append({"label": "Chờ khám TB", "value": round(cho_tb), "trend": "hôm nay",
                          "status": status("cho_kham_tb", cho_tb), "unit": "phút"})

        rows = self.repo.count_emergency_today()
        if rows:
            v = rows[0]["tong_luot_kham"] or 0
            cards.append({"label": "Tổng số ca cấp cứu trong ngày", "value": round(v),
                          "trend": "hôm nay", "status": status("tong_luot_kham", v)})

        rows = self.repo.max_wait_today()
        if rows:
            cho_max = rows[0]["cho_max"] or 0
            cards.append({"label": "Chờ tối đa", "value": round(cho_max), "trend": "hôm nay",
                          "status": status("cho_max", cho_max), "unit": "phút"})

        return cards or data.KPIS
