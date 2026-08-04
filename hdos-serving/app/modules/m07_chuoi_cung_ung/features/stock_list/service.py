"""Business logic /inventory — bảng tồn kho, phân trang + 6 bộ lọc.

CHIP đi kèm danh sách trong CÙNG một lần gọi: hai lần gọi là hai lần chụp ảnh kho,
kho đổi giữa hai lần thì tổng chip không khớp số dòng và người dùng không biết tin
bên nào.

BA CON SỐ KHÁC NHAU, ĐỪNG LẪN — đây là chỗ dễ đọc nhầm nhất của màn hình này:
    `dem`       đếm trên TOÀN danh mục, KHÔNG theo bộ lọc  → số trên 4 chip
    `total`     đếm theo BỘ LỌC đang bật                    → mẫu số phân trang
    `len(items)` số dòng của TRANG hiện tại                 → không hiện ra đâu cả
Lấy `len(items)` làm tổng là lỗi kinh điển của phân trang: trang 1 báo "20 mã"
trong khi bộ lọc khớp 37.
"""

from app.shared import gold
from app.shared.song_song import nap_truoc

from ...common.repository import TRANG_THAI_HOP_LE
from ..stock_kpis.service import _dmy
from .repository import StockListRepository

TRANG_MAC_DINH = 20
TRANG_TRAN = 200

CHUA_DOC_DUOC = "chưa đọc được kho dữ liệu"
# Mặt hàng chưa phân loại hiện dấu gạch, không để trống: ô trống trên bảng đọc
# như lỗi render, còn "–" nói rõ là chưa có phân loại.
CHUA_PHAN_LOAI = "–"

ABC_HOP_LE = ("A", "B", "C", "CHUA")
VEN_HOP_LE = ("V", "E", "N", "CHUA")


class StockListService:
    def __init__(self, repo: StockListRepository):
        self.repo = repo

    def inventory(self, trang_thai=None, tim=None, abc=None, ven=None,
                  phan_loai=None, kho=None, limit=None, offset=None) -> dict:
        loc = {
            "trang_thai": self._trong(trang_thai, TRANG_THAI_HOP_LE),
            "abc": self._trong(abc, ABC_HOP_LE),
            "ven": self._trong(ven, VEN_HOP_LE),
            "phan_loai": gold.safe_str(phan_loai) if phan_loai else None,
            "kho": gold.safe_str(kho) if kho else None,
            "tim": gold.safe_str(tim) if tim else None,
        }
        n = gold.safe_limit(limit, default=TRANG_MAC_DINH, maximum=TRANG_TRAN)
        off = max(0, int(offset or 0))

        # 5 truy vấn độc lập (bộ lọc `loc`/`n`/`off` đã tính xong ở trên nên gọi
        # trước được), câu nào cũng chạy → nạp trước song song rồi 5 dòng dưới
        # trúng cache.
        nap_truoc(
            lambda: self.repo.danh_sach(loc, n, off),
            lambda: self.repo.dem_loc(loc),
            self.repo.dem_theo_trang_thai,
            self.repo.ngay_chot,
            self.repo.bo_loc_co_san,
        )

        rows = self.repo.danh_sach(loc, n, off)
        tong = self.repo.dem_loc(loc)
        dem = self.repo.dem_theo_trang_thai()
        ngay = self.repo.ngay_chot()
        return {
            "items": [self._mat_hang(r) for r in rows] if rows else [],
            # TỔNG theo bộ lọc, KHÔNG phải số dòng trả về. `or 0` chỉ khi đọc hỏng.
            "total": tong or 0,
            "limit": n,
            "offset": off,
            "dem": dem or {},
            "trang_thai": loc["trang_thai"],
            "loc": {k: v for k, v in loc.items() if v and k != "trang_thai"},
            "bo_loc_co_san": self.repo.bo_loc_co_san(),
            "ngay_chot": ngay,
            "ngay_label": f"kho chốt {_dmy(ngay)}" if ngay else CHUA_DOC_DUOC,
        }

    @staticmethod
    def _trong(v, hop_le) -> str | None:
        """Chuẩn hoá + kiểm tập cho phép. Giá trị lạ ⇒ BỎ QUA bộ lọc, không 400.

        Cố ý dễ tính: đây là thứ người dùng bấm trên giao diện, không phải tham số
        máy gọi máy. Trả 400 thì một link cũ dán lại làm trắng cả trang, trong khi
        cái đúng cần hiện là toàn bộ danh sách.
        """
        if not v:
            return None
        x = str(v).strip().upper()
        return x if x in hop_le else None

    @staticmethod
    def _mat_hang(r: dict) -> dict:
        abc = r.get("ma_nhom_abc") or CHUA_PHAN_LOAI
        ven = r.get("ma_nhom_ven") or CHUA_PHAN_LOAI
        return {
            "ma_thuoc_vtyt": r["ma_thuoc_vtyt"],
            "name": r["ten_thuoc_vtyt"],
            "abc_ved": f"{abc}-{ven}",
            "ma_nhom_abc": r.get("ma_nhom_abc"),
            "ma_nhom_ven": r.get("ma_nhom_ven"),
            "current": r.get("ton") or 0,
            "min": r.get("sl_ton_min"),
            "don_vi_tinh": r.get("don_vi_tinh"),
            "expiry": r.get("han_gan_nhat"),
            "so_ngay_con_han": r.get("so_ngay_con_han"),
            "so_lo_con_ton": r.get("so_lo_con_ton") or 0,
            "status": r.get("trang_thai") or "OK",
        }
