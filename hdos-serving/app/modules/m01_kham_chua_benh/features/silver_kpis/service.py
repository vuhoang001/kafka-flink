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
        # CHỈ mock khi KHÔNG ĐỌC ĐƯỢC kho dữ liệu (`_q` trả None: Trino tắt / bảng
        # chưa tạo / SQL sai). Đọc được mà 0 lượt thì trả 0 THẬT.
        #
        # Bản cũ mock luôn cả trường hợp `tong_luot_kham == 0`. Vô hại khi widget
        # neo theo ngày mới nhất có dữ liệu (gần như không bao giờ ra 0), nhưng từ
        # khi lọc theo HÔM NAY thì 0 là trạng thái BÌNH THƯỜNG mỗi sáng trước lúc
        # ingest chạy — và mock sẽ lấp đúng lúc đó bằng số giả trông y như thật,
        # ngay cạnh bảng phòng khám đang rỗng. Ngày chưa có ca phải hiện 0.
        if not rows:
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
