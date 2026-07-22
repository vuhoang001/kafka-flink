"""Business logic /silver/kpis — dựng 4 card từ 1 dòng tổng hợp; fallback mock."""

from app.shared import gold
from app.shared.trino_client import dmy

from ... import data
from ...common.status import status
from .repository import SilverKpisRepository


class SilverKpisService:
    def __init__(self, repo: SilverKpisRepository):
        self.repo = repo

    def silver_kpis(self, ngay) -> list[dict]:
        rows = self.repo.silver_kpis(gold.safe_date(ngay, "ngay"))
        if not rows or rows[0]["tong_luot_kham"] in (None, 0):
            return data.KPIS
        r = rows[0]
        ngay_moi = r["ngay"]

        def card(label, key, value, unit=None):
            c = {"label": label, "value": round(value or 0),
                 "trend": f"ngày {dmy(ngay_moi)}", "status": status(key, value or 0)}
            if unit:
                c["unit"] = unit
            return c

        return [
            card("Tổng lượt khám", "tong_luot_kham", r["tong_luot_kham"]),
            card("Chờ khám TB", "cho_kham_tb", r["cho_kham_tb"], "phút"),
            card("Chờ max", "cho_max", r["cho_max"], "phút"),
            card("Ca cấp cứu", "cap_cuu", r["cap_cuu"]),
        ]
