"""Truy vấn /kpis — kế thừa toàn bộ từ base, không có câu riêng.

Cả 4 thẻ đều dùng truy vấn nền của `BaseNhanSuRepository`, và đó là CÓ CHỦ Ý: mỗi
thẻ có một bảng drill-down mở ra từ chính nó, nên thẻ và bảng phải đọc cùng câu.
Viết câu riêng ở đây là mở đường cho thẻ nói một số mà bảng cộng ra số khác.

  thẻ "Tổng nhân sự"        ↔ tong_nhan_su()      ↔ bảng /staff
  thẻ "Đang nghỉ/phép"      ↔ trang_thai_ky_moi() ↔ bảng /staff (cột Trạng thái)
  thẻ "Thiếu ca trực"       ↔ thieu_ca_truc()     ↔ bảng /shift-gaps
  thẻ "CCHN hết hạn 90 ngày" ↔ cchn_sap_het_han() ↔ bảng /credentials/expiring
"""

from ...common.repository import BaseNhanSuRepository


class KpisRepository(BaseNhanSuRepository):
    pass
