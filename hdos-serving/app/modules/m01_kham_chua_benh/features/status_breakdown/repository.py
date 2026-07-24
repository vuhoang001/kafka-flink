"""Truy vấn /status-breakdown — đếm lượt khám theo trạng thái trên NHIỀU chiều
rồi UNION ALL thành một danh sách phẳng (mỗi dòng = 1 cột của bar chart).

Ba nhóm:
  * "Trạng thái khám"  — join dim_trang_thai_kham (Đang chờ / Đang khám / Đã khám xong)
  * "Xét nghiệm"       — join dim_trang_thai_xn (5 trạng thái)
  * "Cột mốc"          — 3 chỉ số đơn: Đã đăng ký khám, Nhập viện, Thanh toán

"Đã đăng ký khám" = TỔNG lượt khám của ngày (mọi lượt đều đã qua bước đăng ký),
nên nó không phải một trạng thái trong dim mà là một cột mốc tính thẳng từ fact.

Hai điểm khác cách viết thẳng từ fact:
  * DIM đứng bên TRÁI (`dim LEFT JOIN fact`) nên trạng thái KHÔNG có lượt nào vẫn
    ra dòng total=0 — bar chart giữ nguyên số cột khi đổi ngày, không nhảy cột.
  * Lọc ngày nằm trong ĐIỀU KIỆN JOIN chứ không phải WHERE: đặt ở WHERE thì
    LEFT JOIN thoái hoá thành INNER JOIN và mất đúng các cột 0 vừa nói.

`ngay` None ⇒ current_date (mặc định hôm nay).
"""

from ...common.repository import BaseKcbRepository


class StatusBreakdownRepository(BaseKcbRepository):
    def status_breakdown(self, ngay: str | None):
        src = self.silver
        moc = f"DATE '{ngay}'" if ngay else "current_date"
        cung_ngay = f"date({src.ts('f.time_dang_ky_kham')}) = {moc}"

        fact = src.table("fact_kham_chua_benh")
        dim_kham = src.table("dim_trang_thai_kham")
        dim_xn = src.table("dim_trang_thai_xn")
        dim_tt = src.table("dim_tt_thanh_toan")

        return self._q(
            f"WITH trang_thai_kham AS ("
            f"    SELECT 'Trạng thái khám' AS nhom, d.trang_thai_kham_desc AS status, "
            f"           count(f.so_kham_benh_id) AS total, d.trang_thai_kham_id AS thu_tu "
            f"    FROM {dim_kham} d "
            f"    LEFT JOIN {fact} f "
            f"           ON f.trang_thai_kham_id = d.trang_thai_kham_id AND {cung_ngay} "
            f"    GROUP BY d.trang_thai_kham_id, d.trang_thai_kham_desc"
            f"), "
            f"trang_thai_xet_nghiem AS ("
            f"    SELECT 'Xét nghiệm' AS nhom, d.trang_thai_xn_desc AS status, "
            f"           count(f.so_kham_benh_id) AS total, d.trang_thai_xn_id AS thu_tu "
            f"    FROM {dim_xn} d "
            f"    LEFT JOIN {fact} f "
            f"           ON f.trang_thai_xn_id = d.trang_thai_xn_id AND {cung_ngay} "
            f"    GROUP BY d.trang_thai_xn_id, d.trang_thai_xn_desc"
            f"), "
            f"dang_ky_kham AS ("
            f"    SELECT 'Cột mốc' AS nhom, 'Đã đăng ký khám' AS status, "
            f"           count(f.so_kham_benh_id) AS total, 1 AS thu_tu "
            f"    FROM {fact} f "
            f"    WHERE {cung_ngay}"
            f"), "
            f"nhap_vien AS ("
            f"    SELECT 'Cột mốc' AS nhom, 'Nhập viện' AS status, "
            f"           count(f.so_kham_benh_id) AS total, 2 AS thu_tu "
            f"    FROM {fact} f "
            f"    JOIN {dim_kham} d ON d.trang_thai_kham_id = f.trang_thai_kham_id "
            f"    WHERE {cung_ngay} AND f.trang_thai_nhap_vien = true "
            f"      AND d.trang_thai_kham_desc = 'Đã khám xong'"
            f"), "
            f"thanh_toan AS ("
            f"    SELECT 'Cột mốc' AS nhom, 'Thanh toán' AS status, "
            f"           count(f.so_kham_benh_id) AS total, 3 AS thu_tu "
            f"    FROM {fact} f "
            f"    JOIN {dim_tt} dtt ON dtt.ma_tt_thanh_toan = f.ma_tt_thanh_toan "
            f"    JOIN {dim_kham} dk ON dk.trang_thai_kham_id = f.trang_thai_kham_id "
            f"    WHERE {cung_ngay} AND dtt.ma_thanh_toan_decs = 'Đã thanh toán' "
            f"      AND dk.trang_thai_kham_desc = 'Đã khám xong'"
            f") "
            f"SELECT * FROM trang_thai_kham "
            f"UNION ALL SELECT * FROM trang_thai_xet_nghiem "
            f"UNION ALL SELECT * FROM dang_ky_kham "
            f"UNION ALL SELECT * FROM nhap_vien "
            f"UNION ALL SELECT * FROM thanh_toan "
            f"ORDER BY nhom, thu_tu", [])
