"""Truy vấn 3 endpoint kế thừa đọc MART DƯỢC CỦA PARTNER (`polaris.hdos_dw`).

Ba bảng này là số THẬT, nhưng của một hệ khác với phần tồn kho ở trên:

  · `mart_inventory_status`  — tồn kho theo tên thuốc (đã gộp sẵn, không có lô/kho)
  · `mart_pharmacy_revenue`  — doanh thu thuốc theo ngày
  · `mart_drug_consumption`  — tiêu thụ thuốc theo tiền

KHÔNG JOIN ĐƯỢC với `dim_thuoc_vtyt` của ta: mart partner khoá theo `medicineid`
số và chỉ phơi ra `ten_thuoc`, còn danh mục của ta khoá `ma_thuoc_vtyt`
('T0001'). Nối bằng TÊN là cái bẫy hiển nhiên nhất ở đây — "Paracetamol 500mg"
hai bên viết khác nhau một dấu cách là ra hai mặt hàng. Muốn nối thì phải có bảng
ánh xạ, chưa ai dựng.

Vì thế con số tồn kho ở `/inventory-real` CÓ THỂ KHÁC `/inventory`. Đó không phải
lỗi: hai nguồn, hai kỳ chốt, hai danh mục. Đừng "sửa" cho chúng bằng nhau.

SQL ghi TÊN BẢNG ĐỦ qua `self.gold.table()`, khác code cũ viết tên trơn
(`FROM mart_inventory_status`) rồi dựa vào catalog mặc định của session Trino.
Tên trơn chạy đúng cho tới ngày ai đó đổi `TRINO_CATALOG`, và lúc đó nó hỏng ở
chỗ không ai nghĩ tới.
"""

from ...common.repository import BaseKhoRepository


class PartnerMartsRepository(BaseKhoRepository):
    def ton_kho_partner(self, limit: int) -> list[dict] | None:
        return self._q(
            f"SELECT ten_thuoc, don_vi_tinh, CAST(ton_kho AS double) AS ton_kho "
            f"FROM {self.gold.table('mart_inventory_status')} "
            f"ORDER BY ton_kho DESC "
            f"LIMIT {limit}", None)

    def doanh_thu_duoc(self, limit: int) -> list[dict] | None:
        return self._q(
            f"SELECT date_key, year, month, so_phieu, "
            f"       CAST(doanh_thu_thuoc AS double) AS doanh_thu_thuoc "
            f"FROM {self.gold.table('mart_pharmacy_revenue')} "
            f"ORDER BY date_key DESC "
            f"LIMIT {limit}", None)

    def tieu_thu(self, limit: int) -> list[dict] | None:
        return self._q(
            f"SELECT ten_thuoc, hoat_chat, "
            f"       CAST(tong_so_luong AS double) AS tong_so_luong, "
            f"       CAST(tong_tien AS double) AS tong_tien "
            f"FROM {self.gold.table('mart_drug_consumption')} "
            f"ORDER BY tong_tien DESC "
            f"LIMIT {limit}", None)
