"""Business logic /byt-criteria — Top N tiêu chí cần cải thiện.

Trả về OBJECT có nhãn kỳ, không phải mảng trần. Mảng trần thì giao diện không có
chỗ nào nói "đây là số của quý nào", mà đó chính là thông tin dễ hiểu sai nhất
trên màn hình này: kỳ đang chấm dở và kỳ đã chốt trông giống hệt nhau.
"""

from app.shared import gold
from app.shared.song_song import nap_truoc

from ...common.repository import KY_QUY
from .repository import CriteriaTopRepository

TOP_MAC_DINH = 10
TOP_TRAN = 83                      # cả bộ tiêu chí — không có lý do cho phép hơn

CHUA_DOC_DUOC = "chưa đọc được kho dữ liệu"


class CriteriaTopService:
    def __init__(self, repo: CriteriaTopRepository):
        self.repo = repo

    def top(self, ma_ky=None, limit=None) -> dict:
        ky = self._ky(ma_ky)
        n = gold.safe_limit(limit, default=TOP_MAC_DINH, maximum=TOP_TRAN)
        # Hai truy vấn độc lập. `ky_hien_hanh` nằm sau một nhánh `if` nhưng nhánh
        # đó chỉ tắt khi Trino lỗi — đường chạy bình thường luôn cần cả hai.
        nap_truoc(
            lambda: self.repo.top_can_cai_thien(ky, n),
            lambda: self.repo.ky_hien_hanh("fact_danh_gia_tieu_chi_chat_luong", KY_QUY),
        )

        rows = self.repo.top_can_cai_thien(ky, n)
        if rows is None:
            return {"items": [], "ma_ky": ky, "ky_label": CHUA_DOC_DUOC, "limit": n}
        hien = self.repo.ky_hien_hanh("fact_danh_gia_tieu_chi_chat_luong", KY_QUY)
        ten_ky = rows[0].get("ten_ky") if rows else (hien or {}).get("ten_ky")
        return {
            "items": [self._row(r) for r in rows],
            "ma_ky": ky or (hien or {}).get("ma_ky"),
            "ky_label": ten_ky,
            "limit": n,
        }

    def _ky(self, ma_ky) -> str | None:
        """Làm sạch + kiểm tồn tại. Mã lạ ⇒ None ⇒ lùi về kỳ hiện hành.

        Cố ý KHÔNG trả 400: đây là tham số của một dropdown trên giao diện, một
        link cũ dán lại không được làm trắng cả biểu đồ. Kỳ đang dùng luôn được
        trả lại trong `ma_ky` nên giao diện biết mình đang xem kỳ nào.
        """
        if not ma_ky:
            return None
        an_toan = gold.safe_str(ma_ky)
        return an_toan if self.repo.ky_hop_le(an_toan) else None

    @staticmethod
    def _row(r: dict) -> dict:
        return {
            "ma_tieu_chi": r["ma_tieu_chi"],
            "ten_tieu_chi": r.get("ten_tieu_chi"),
            "ma_phan": r.get("ma_phan"),
            "ten_phan": r.get("ten_phan"),
            "ma_chuong": r.get("ma_chuong"),
            "diem": float(r["diem"]) if r.get("diem") is not None else None,
            "diem_toi_da": r.get("diem_toi_da"),
            "nguon_du_lieu": r.get("nguon_du_lieu"),
            "ghi_chu": r.get("ghi_chu") or None,
        }
