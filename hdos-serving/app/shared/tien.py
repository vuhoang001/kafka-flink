"""Quy đổi số tiền sang cặp (giá trị, đơn vị) để hiển thị trên card.

TÁCH RA MỘT CHỖ vì bốn card của M06 và mọi drawer đều phải nói cùng một ngôn ngữ:
card ghi "14,3 triệu" mà bảng bên dưới ghi "0,01 tỷ" thì người đọc phải tự quy đổi
mỗi lần liếc mắt, và sớm muộn có người quy đổi sai.

MỘT ĐƠN VỊ DUY NHẤT — "triệu" (03/08/2026, theo yêu cầu).
Trước đó hàm này chọn đơn vị THÍCH ỨNG theo độ lớn (đ / triệu / tỷ). Nó đúng về mặt
số học nhưng sai về mặt đọc: cùng một màn hình có card "2,84 tỷ", card "14,3 triệu"
và ô "550.000 đ", nên muốn so hai con số cạnh nhau là phải nhẩm quy đổi. Nay mọi số
tiền đều ra "triệu", so trực tiếp được, không cần đọc đơn vị.

Đánh đổi đã biết và CHẤP NHẬN: số rất nhỏ (đuôi kỳ mart có ngày cụt ~50.861 đ) hiện
thành "0,05 triệu", và số rất lớn (mart cộng dồn 66 tỷ) hiện thành "66.000 triệu".
Vì thế giữ 2 chữ số thập phân chứ không phải 1 — cắt còn 1 chữ số thì mọi khoản dưới
50 nghìn đồng cùng hiện "0 triệu" và không phân biệt được với 0 thật.

Số ÂM vẫn giữ dấu (hoàn ứng, điều chỉnh giảm): bỏ dấu đi là biến một khoản trả lại
thành một khoản thu.
"""

TY = 1_000_000_000
TRIEU = 1_000_000

DON_VI = "triệu"


def tien(v: float | None) -> tuple[float, str]:
    """Số tiền VNĐ → (giá trị quy về TRIỆU, đơn vị). None → (0, 'triệu')."""
    if not v:
        return 0, DON_VI
    return round(v / TRIEU, 2), DON_VI


def nhan_tien(v: float | None) -> str:
    """Số tiền → chuỗi kèm đơn vị, dùng trong `trend` của card ("14,3 triệu").

    Dấu phân cách theo quy ước VN: chấm cho hàng nghìn, phẩy cho thập phân.
    """
    gia_tri, don_vi = tien(v)
    # Phần nguyên phải có dấu chấm hàng nghìn: "66.000 triệu" chứ không "66000 triệu".
    nguyen, _, thap_phan = f"{gia_tri:,.2f}".partition(".")
    nguyen = nguyen.replace(",", ".")
    thap_phan = thap_phan.rstrip("0")
    return (f"{nguyen},{thap_phan}" if thap_phan else nguyen) + f" {don_vi}"
