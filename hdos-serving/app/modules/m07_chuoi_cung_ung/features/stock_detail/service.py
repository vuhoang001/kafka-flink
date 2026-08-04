"""Business logic /inventory/{ma_thuoc_vtyt} — drawer "Chi tiết" của spec.

Spec ghi cột Action đổi thành "Chi tiết": bấm vào một dòng thì hiện thông tin chi
tiết của mặt hàng. Bảng danh sách gộp tồn theo mã, nên thứ drawer này thêm vào
chính là phần bị gộp mất: TỪNG LÔ ở TỪNG KHO, kèm hạn dùng của riêng lô đó.

Đó cũng là lý do drawer không thể thay bằng việc mở rộng bảng: một mặt hàng có
1–3 lô × 1–2 kho, nhét vào bảng thì 100 mã thành ~230 dòng và cột "Tồn" mất nghĩa
(người đọc không biết dòng nào là tổng, dòng nào là thành phần).
"""

from fastapi import HTTPException

from app.shared import gold
from app.shared.song_song import nap_truoc

from ..stock_kpis.service import _dmy
from ..stock_list.service import StockListService
from .repository import StockDetailRepository


class StockDetailService:
    def __init__(self, repo: StockDetailRepository):
        self.repo = repo

    def detail(self, ma_thuoc_vtyt: str) -> dict:
        ma = gold.safe_str(ma_thuoc_vtyt)
        rows = self.repo.mat_hang(ma)
        # None = KHÔNG ĐỌC ĐƯỢC (Trino tắt / bảng chưa có) → 503.
        # []   = đọc được nhưng danh mục không có mã đó       → 404.
        # Gộp hai nhánh này làm một là lỗi đã vấp lúc chạy thật: mã không tồn tại
        # bị trả 503, nghĩa là khi kho dữ liệu hỏng THẬT thì màn hình lại nói
        # "không có mặt hàng này" và người đi sửa tìm nhầm chỗ.
        if rows is None:
            raise HTTPException(503, "Chưa đọc được kho dữ liệu tồn kho")
        if not rows:
            raise HTTPException(404, f"Không có mặt hàng '{ma_thuoc_vtyt}' trong danh mục")
        row = rows[0]

        # 3 truy vấn còn lại độc lập nhau → nạp trước song song. Đặt SAU hai guard
        # ở trên có chủ ý: mã không tồn tại thì endpoint trả 404, chạy trước ba câu
        # này là làm việc cho một phản hồi lỗi.
        nap_truoc(
            lambda: self.repo.cac_lo(ma),
            lambda: self.repo.mo_ta_phan_nhom(row.get("ma_nhom_abc"),
                                              row.get("ma_nhom_ven")),
            self.repo.ngay_chot,
        )

        lo = self.repo.cac_lo(ma) or []
        mo_ta = self.repo.mo_ta_phan_nhom(row.get("ma_nhom_abc"), row.get("ma_nhom_ven"))
        ngay = self.repo.ngay_chot()
        return {
            # Dùng lại đúng bộ mapping của bảng danh sách: hai chỗ hiện cùng một
            # mặt hàng thì phải ra cùng một con số, kể cả khi ai đó đổi cách tính.
            "mat_hang": StockListService._mat_hang(row),
            "lo": [self._lo(x) for x in lo],
            "ten_hoat_chat": row.get("ten_hoat_chat"),
            "ham_luong": row.get("ham_luong"),
            "ma_duong_dung": row.get("ma_duong_dung"),
            "duong_dung": row.get("duong_dung"),
            "so_dang_ky": row.get("so_dang_ky"),
            "ma_nhom_byt": row.get("ma_nhom_byt"),
            "phan_loai": row.get("phan_loai"),
            "co_dau_thau": row.get("co_dau_thau"),
            "so_qd_thau": row.get("so_qd_thau"),
            "so_luong_thau": row.get("so_luong_thau"),
            "don_gia_thau": row.get("don_gia_thau"),
            **mo_ta,
            "ngay_chot": ngay,
            "ngay_label": f"kho chốt {_dmy(ngay)}" if ngay else None,
        }

    @staticmethod
    def _lo(r: dict) -> dict:
        return {
            "so_lo": r["so_lo"],
            "ma_kho": r["ma_kho"],
            "ten_kho": r.get("ten_kho"),
            "sl_ton_kho": r.get("sl_ton_kho") or 0,
            "han_su_dung": r.get("han_su_dung"),
            "so_ngay_con_han": r.get("so_ngay_con_han"),
        }
