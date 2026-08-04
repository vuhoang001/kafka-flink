"""Business logic /byt-criteria/detail — bảng 83 tiêu chí, phân trang + lọc kỳ/phần.

BA CON SỐ KHÁC NHAU, ĐỪNG LẪN (cùng bài học bảng tồn kho M07):
    `total`      tổng dòng KHỚP BỘ LỌC          → mẫu số phân trang
    `so_co_diem` số tiêu chí ĐÃ VÀO trung bình  → mẫu số của điểm TB trên card
    `len(items)` số dòng của TRANG hiện tại     → không hiện ra đâu cả
`total` và `so_co_diem` lệch nhau đúng bằng số tiêu chí chưa chấm / không áp dụng,
và chính khoảng lệch đó là thứ người mở drill-down muốn nhìn.
"""

from app.shared import gold
from app.shared.song_song import nap_truoc

from ...common.repository import KY_QUY
from .repository import CriteriaDetailRepository

TRANG_MAC_DINH = 20
TRANG_TRAN = 100

CHUA_DOC_DUOC = "chưa đọc được kho dữ liệu"
PHAN_HOP_LE = ("A", "B", "C", "D", "E")


class CriteriaDetailService:
    def __init__(self, repo: CriteriaDetailRepository):
        self.repo = repo

    def detail(self, ma_ky=None, ma_phan=None, limit=None, offset=None) -> dict:
        ky = self._ky(ma_ky)
        phan = self._phan(ma_phan)
        n = gold.safe_limit(limit, default=TRANG_MAC_DINH, maximum=TRANG_TRAN)
        off = max(0, int(offset or 0))

        # 3 truy vấn độc lập, tham số đã chốt xong ở trên → nạp trước song song.
        nap_truoc(
            lambda: self.repo.danh_sach(ky, phan, n, off),
            lambda: self.repo.dem(ky, phan),
            lambda: self.repo.ky_hien_hanh("fact_danh_gia_tieu_chi_chat_luong", KY_QUY),
        )

        rows = self.repo.danh_sach(ky, phan, n, off)
        dem = self.repo.dem(ky, phan)
        hien = self.repo.ky_hien_hanh("fact_danh_gia_tieu_chi_chat_luong", KY_QUY)
        ky_dang_xem = ky or (hien or {}).get("ma_ky")
        ten_ky = (rows[0].get("ten_ky") if rows else None) or (hien or {}).get("ten_ky")

        diem_tb = (dem or {}).get("diem_tb")
        return {
            "items": [self._row(r) for r in rows] if rows else [],
            "total": (dem or {}).get("tong") or 0,
            "limit": n,
            "offset": off,
            "ma_ky": ky_dang_xem,
            "ky_label": ten_ky if rows is not None else CHUA_DOC_DUOC,
            "ma_phan": phan,
            "so_co_diem": (dem or {}).get("co_diem") or 0,
            "diem_tb": round(float(diem_tb), 2) if diem_tb is not None else None,
        }

    def _ky(self, ma_ky) -> str | None:
        """Mã kỳ lạ ⇒ None ⇒ lùi về kỳ hiện hành, không trả 400 (xem criteria_top)."""
        if not ma_ky:
            return None
        an_toan = gold.safe_str(ma_ky)
        return an_toan if self.repo.ky_hop_le(an_toan) else None

    @staticmethod
    def _phan(v) -> str | None:
        if not v:
            return None
        x = str(v).strip().upper()
        return x if x in PHAN_HOP_LE else None

    @staticmethod
    def _row(r: dict) -> dict:
        # `co_du_lieu` NULL ⇒ True: bản ghi mới nộp không điền cờ thì mặc định là
        # có số liệu (cùng quy ước với `coalesce` bên SQL).
        co = r.get("co_du_lieu")
        return {
            "ma_tieu_chi": r["ma_tieu_chi"],
            "ten_tieu_chi": r.get("ten_tieu_chi"),
            "ma_phan": r.get("ma_phan"),
            "ten_phan": r.get("ten_phan"),
            "ma_chuong": r.get("ma_chuong"),
            "ten_chuong": r.get("ten_chuong"),
            "diem": float(r["diem"]) if r.get("diem") is not None else None,
            "diem_toi_da": r.get("diem_toi_da"),
            "co_du_lieu": True if co is None else bool(co),
            "nguon_du_lieu": r.get("nguon_du_lieu"),
            "ghi_chu": r.get("ghi_chu") or None,
        }
