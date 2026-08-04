"""Business logic /supplies — kiểm kê vật tư phòng mổ.

ĐÂY LÀ TIÊU HAO, KHÔNG PHẢI TỒN KHO. Bản mock cũ hiện `stock_pct` (% tồn) kèm nhãn
OK/LOW/CRITICAL và một dòng "đã đặt auto-order → M07". Không dựng lại: mức tồn và
điểm đặt hàng thuộc M07 (kho), `fact_vat_tu_phau_thuat` chỉ ghi ĐÃ DÙNG BAO NHIÊU
trong ca mổ. Đổi số tiêu hao thành thanh % tồn là bịa ra một con số mà kho không
hề xác nhận — rồi ai đó sẽ đặt hàng theo nó.

Cái làm được, và đúng nghĩa "kiểm kê tự động" của spec: mỗi mặt hàng dùng bao
nhiêu, trên bao nhiêu ca, trong khoảng ngày nào.
"""

from functools import partial

from app.shared.song_song import nap_truoc
from app.shared.trino_client import dmy

from .repository import OrSuppliesRepository


class OrSuppliesService:
    def __init__(self, repo: OrSuppliesRepository):
        self.repo = repo

    def supplies(self, tu_ngay: str | None = None, den_ngay: str | None = None) -> dict:
        # Hai truy vấn độc lập, cả hai đều chạy → nạp trước song song.
        nap_truoc(partial(self.repo.kiem_ke, tu_ngay, den_ngay), self.repo.ngay_bao_cao)

        rows = self.repo.kiem_ke(tu_ngay, den_ngay)
        ngay = self.repo.ngay_bao_cao()
        items = [
            {
                "ma_vat_tu": r["ma_vat_tu"],
                "ten_vat_tu": r.get("ten_vat_tu") or r["ma_vat_tu"],
                "nhom_vat_tu": r.get("nhom_vat_tu"),
                "don_vi": r.get("don_vi"),
                "so_luong": r.get("so_luong") or 0,
                "so_ca": r.get("so_ca") or 0,
            }
            for r in rows
        ] if rows else []
        return {
            "items": items,
            "tong_dong": len(items),
            "ngay": ngay,
            "ngay_label": self._nhan_khoang(ngay, tu_ngay, den_ngay),
        }

    @staticmethod
    def _nhan_khoang(ngay: str | None, tu_ngay: str | None, den_ngay: str | None) -> str | None:
        if tu_ngay and den_ngay:
            return f"{dmy(tu_ngay)} → {dmy(den_ngay)}"
        if tu_ngay:
            return f"từ {dmy(tu_ngay)}"
        if den_ngay:
            return f"tới {dmy(den_ngay)}"
        return f"ngày {dmy(ngay)}" if ngay else None
