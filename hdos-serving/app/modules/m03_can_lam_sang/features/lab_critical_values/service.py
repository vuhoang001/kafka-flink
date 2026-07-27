"""Business logic /lab/critical-values.

Theo spec, bảng này gồm 6 cột dữ liệu: Mã BN · Tên BN · Xét nghiệm · Kết quả ·
Reference · BS điều trị. Hai cột còn lại của bản mock — "Trạng thái (chưa ack · N
phút)" và "Hành động (re-push)" — spec đánh dấu No nên ĐÃ BỎ: HIS không lưu mốc bác
sĩ xác nhận, không có mốc đó thì không tính được "đã trôi qua bao lâu", và một nút
re-push không có hệ thống nhận đầu bên kia chỉ là nút giả.

Ghép chuỗi hiển thị TẠI ĐÂY (kết quả + đơn vị, khoảng tham chiếu) thay vì để FE
làm: cả hai đều có nhánh null lắt léo, viết một lần ở một chỗ thì không lệch.
"""

from .repository import CriticalValuesRepository

PLACEHOLDER = "—"


def _so(v, decimals: int | None = None) -> str | None:
    """Số về từ Trino (Decimal→float) thành chuỗi hiển thị.

    `decimals=None` ⇒ tự rút gọn: bỏ đuôi .0 và số 0 thừa (6.4000 → '6.4', 12 → '12').
    Truyền `decimals` để ÉP số chữ số thập phân — dùng khi hiển thị một KHOẢNG, xem
    `_khoang`.
    """
    if v is None:
        return None
    f = float(v)
    if decimals is not None:
        return f"{f:.{decimals}f}"
    return str(int(f)) if f.is_integer() else f"{f:g}"


def _so_le(v) -> int:
    """Số chữ số thập phân có nghĩa của một giá trị (5.0 → 0, 3.5 → 1, 0.125 → 3)."""
    if v is None:
        return 0
    f = float(v)
    return 0 if f.is_integer() else len(f"{f:g}".split(".")[-1])


class CriticalValuesService:
    def __init__(self, repo: CriticalValuesRepository):
        self.repo = repo

    def critical_values(self, limit: int) -> list[dict]:
        rows = self.repo.critical_values(limit)
        if not rows:
            return []
        return [self._row(r, i) for i, r in enumerate(rows)]

    def _row(self, r: dict, index: int) -> dict:
        return {
            # id_kq_xn là PK thật; chỉ khi thiếu mới rơi về số thứ tự để FE có rowKey.
            "id": r.get("id_kq_xn") or f"CV-{index + 1}",
            "ma_benh_nhan": r["ma_benh_nhan"],
            "ten_benh_nhan": r["ten_benh_nhan"],
            "ten_xn": r.get("ten_xn") or PLACEHOLDER,
            "ket_qua": self._ket_qua(r),
            "reference": self._khoang(r.get("ref_low"), r.get("ref_high")),
            "critical": self._khoang(r.get("critical_low"), r.get("critical_high")),
            "bs_dieu_tri": r.get("bs_dieu_tri") or PLACEHOLDER,
            "t_tra_kq": r.get("t_tra_kq"),
        }

    def _ket_qua(self, r: dict) -> str:
        """Một chỉ số có thể ĐỊNH LƯỢNG (gia_tri_so) hoặc ĐỊNH TÍNH (gia_tri_text =
        "Dương tính"), nên không được giả định cột nào luôn có. Ưu tiên text vì đó
        là cái bên gửi đã định dạng sẵn để đọc."""
        text = (r.get("gia_tri_text") or "").strip()
        if not text:
            text = _so(r.get("gia_tri_so")) or ""
        don_vi = (r.get("don_vi") or "").strip()
        if not text:
            return PLACEHOLDER
        return f"{text} {don_vi}".strip()

    def _khoang(self, low, high) -> str:
        """'3.5 – 5.0'. Chỉ có một đầu thì hiện dạng bất đẳng thức thay vì bịa đầu kia.

        HAI ĐẦU LUÔN CÙNG SỐ CHỮ SỐ THẬP PHÂN. Rút gọn riêng từng đầu sẽ ra
        '3.5 – 5' — trên bảng kết quả lâm sàng, một khoảng mà hai đầu lệch định dạng
        đọc như lỗi hiển thị, và người đọc phải dừng lại nghĩ xem có phải mình nhìn nhầm.
        """
        n = max(_so_le(low), _so_le(high))
        lo, hi = _so(low, n), _so(high, n)
        if lo and hi:
            return f"{lo} – {hi}"
        if hi:
            return f"< {hi}"
        if lo:
            return f"> {lo}"
        return PLACEHOLDER
