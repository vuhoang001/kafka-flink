"""Truy vấn cho /kpis.

Ngoài 3 số nền của gold partner (công suất giường, census, LOS) ở
BaseNoiTruRepository, slice này thêm `hospital_bor()` — BOR toàn viện tính THẲNG
từ silver luồng ingest (giường M02 ta seed), để 2 card "BOR toàn viện" và
"Giường đang dùng" phản ánh đúng dữ liệu vừa nạp thay vì mart partner.
"""

from ...common.repository import BaseNoiTruRepository


class KpisRepository(BaseNoiTruRepository):
    def hospital_bor(self) -> dict | None:
        """BOR toàn viện từ silver: giường đang dùng / tổng giường.

        • giuong_dang_su_dung = số GIƯỜNG (distinct) đang có người nằm = có một sự
          kiện giường CÒN MỞ (`time_ket_thuc_nam IS NULL`). KHÔNG lọc theo
          `loai_su_kien_giuong_id = 1`: ca chuyển giường thì sự kiện đang mở của họ
          là loại 2 (Đổi giường), lọc =1 sẽ bỏ sót đúng các giường đó. Sự kiện Giải
          phóng (loại 3) luôn có `time_ket_thuc_nam` nên không lẫn vào đây.
        • tong_so_giuong = count(*) dim_giuong_benh (danh mục giường vật lý).

        Trả None khi Trino chưa trả lời → service giữ số mock.
        """
        rows = self._q(
            f"WITH dang_dung AS ("
            f"  SELECT count(DISTINCT ma_giuong_benh) AS is_use "
            f"  FROM {self.silver.table('fact_giuong_thay_doi')} "
            f"  WHERE time_ket_thuc_nam IS NULL"
            f"), total_beds AS ("
            f"  SELECT count(1) AS total FROM {self.silver.table('dim_giuong_benh')}"
            f") "
            f"SELECT is_use AS giuong_dang_su_dung, "
            f"       total  AS tong_so_giuong, "
            f"       total - is_use AS so_giuong_kha_dung, "
            f"       round(is_use * 100.0 / nullif(total, 0), 1) AS bor_pct "
            f"FROM dang_dung CROSS JOIN total_beds", None)
        return rows[0] if rows else None
