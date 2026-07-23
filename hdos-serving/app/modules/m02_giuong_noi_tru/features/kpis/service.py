"""Business logic /kpis — BOR + giường đang dùng + LOS là số thật; Sepsis giữ
mock (HIS không chấm NEWS2 và cũng chưa có model dự báo xuất viện).

Thứ tự card là HỢP ĐỒNG: FE khớp drill-down theo NHÃN card, nên đổi nhãn ở đây
thì phải đổi `*_KPI_KEY` trong `inpatient.constants.ts` — nếu không mũi tên trên
tile sẽ im lặng ngừng mở drawer.
"""

from app.shared import gold
from app.shared.trino_client import dmy

from ...common.status import bor_status, los_status
from ... import data
from .repository import KpisRepository


class KpisService:
    def __init__(self, repo: KpisRepository):
        self.repo = repo

    def kpis(self) -> list[dict]:
        cards = [dict(c) for c in data.KPIS]

        depts = gold.with_bor(self.repo.bed_occupancy())
        if depts:
            bor = gold.bor_toan_vien(depts)
            tong_giuong = sum(d["beds"] for d in depts)
            dang_dung = sum(d["occupied"] for d in depts)
            asof = self.repo.census_date()
            # Luôn gắn mốc census: dữ liệu HIS dừng ở ~2026-06, ghi "hôm nay" là sai.
            moc = f" · census {dmy(asof)}" if asof else ""
            if bor is not None:
                cards[0] = {**cards[0], "value": bor, "status": bor_status(bor)}
            cards[1] = {**cards[1], "value": f"{dang_dung}/{tong_giuong}",
                        "trend": f"{tong_giuong - dang_dung} trống{moc}"}

        los = self.repo.los_noi_tru()
        if los is not None:
            # Thay card 'Dự báo xuất viện' (AI mock, không có nguồn) bằng LOS thật.
            cards[3] = {"label": "LOS trung bình", "value": los, "unit": "ngày",
                        "trend": "khoa nội trú · gold mart", "status": los_status(los)}

        return cards
