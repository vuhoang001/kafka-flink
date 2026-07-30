"""Quy đổi số tiền sang cặp (giá trị, đơn vị) để hiển thị trên card.

TÁCH RA MỘT CHỖ vì bốn card của M06 và mọi drawer đều phải nói cùng một ngôn ngữ:
card ghi "14,3 triệu" mà bảng bên dưới ghi "0,01 tỷ" thì người đọc phải tự quy đổi
mỗi lần liếc mắt, và sớm muộn có người quy đổi sai.

VÌ SAO ĐƠN VỊ THÍCH ỨNG, không cố định "tỷ" như card doanh thu của Executive
Dashboard: bệnh viện trong bộ dữ liệu này có 50 giường, doanh thu một ngày cỡ mươi
triệu. Ép về tỷ thì mọi card hiện "0,01" và không phân biệt nổi ngày tốt với ngày
xấu. Ngược lại, doanh thu lũy kế tháng lại lên tới hàng trăm triệu — không có một
đơn vị nào đúng cho cả hai.

Số ÂM vẫn giữ dấu (hoàn ứng, điều chỉnh giảm): bỏ dấu đi là biến một khoản trả lại
thành một khoản thu.
"""

TY = 1_000_000_000
TRIEU = 1_000_000


def tien(v: float | None) -> tuple[float, str]:
    """Số tiền VNĐ → (giá trị đã quy đổi, đơn vị). None → (0, 'đ')."""
    if not v:
        return 0, "đ"
    do_lon = abs(v)
    if do_lon >= TY:
        return round(v / TY, 2), "tỷ"
    if do_lon >= TRIEU:
        return round(v / TRIEU, 1), "triệu"
    return round(v), "đ"


def nhan_tien(v: float | None) -> str:
    """Số tiền → chuỗi kèm đơn vị, dùng trong `trend` của card ("14,3 triệu").

    Dấu phân cách theo quy ước VN: chấm cho hàng nghìn, phẩy cho thập phân.
    """
    gia_tri, don_vi = tien(v)
    if don_vi == "đ":
        return f"{gia_tri:,.0f}".replace(",", ".") + " đ"
    return f"{gia_tri:.2f}".rstrip("0").rstrip(".").replace(".", ",") + f" {don_vi}"
