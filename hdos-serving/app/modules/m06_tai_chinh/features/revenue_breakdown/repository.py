"""Truy vấn /revenue/breakdown — cơ cấu doanh thu theo đối tượng thanh toán."""

from ...common.repository import DOANH_THU_SQL, BaseTaiChinhRepository


class RevenueBreakdownRepository(BaseTaiChinhRepository):
    def theo_doi_tuong(self, tu_key: int, den_key: int) -> list[dict] | None:
        """Doanh thu gom theo ĐỐI TƯỢNG THANH TOÁN trong khoảng ngày.

        ĐI TỪ `dim_doi_tuong_thanh_toan` VÀ LEFT JOIN sang fact: đối tượng không
        phát sinh đồng nào trong kỳ vẫn phải có miếng 0% trên biểu đồ tròn. Đi từ
        fact thì "BH tư nhân" biến mất khỏi chú giải, và người xem không phân biệt
        được "không có ai" với "hạng mục đã bị bỏ".

        Điều kiện ngày nằm trong mệnh đề ON, không phải WHERE — WHERE làm LEFT JOIN
        thoái hoá thành INNER JOIN và mất đúng những miếng vừa nói.

        TỶ LỆ % TÍNH Ở SERVICE, không dùng window `sum(sum(...)) OVER ()` như spec
        viết: đối tượng có doanh thu 0 thì window vẫn chạy nhưng phép chia phải
        chặn mẫu số rỗng, và chặn ở một chỗ trong Python dễ đọc hơn lồng
        `nullif` vào giữa câu.
        """
        return self._q(
            f"SELECT CAST(d.doi_tuong_key AS integer) AS doi_tuong_key, "
            f"       d.ten_doi_tuong, d.nhom, "
            f"       coalesce(sum(f.thanh_tien), 0) AS doanh_thu, "
            f"       coalesce(sum(f.bhyt_tra), 0) AS bhyt_tra, "
            # Tách 03/08/2026 — quỹ BHYT ≠ bảo hiểm tư nhân. Đi qua `cot_bh_tu()`
            # vì cột có thể CHƯA TỒN TẠI (dòng cũ / dữ liệu đối tác).
            f"       coalesce(sum({self.cot_bh_tu()}), 0) AS bh_tu_tra, "
            f"       coalesce(sum(f.bncct), 0) AS bncct, "
            f"       coalesce(sum(f.bntt), 0) AS bntt, "
            f"       CAST(count(f.id_thu_ngan) AS integer) AS so_dong "
            f"FROM {self.t('dim_doi_tuong_thanh_toan')} d "
            f"LEFT JOIN {self.t('fact_thu_ngan')} f "
            f"  ON f.doi_tuong_key = d.doi_tuong_key "
            f" AND f.date_key BETWEEN {tu_key} AND {den_key} "
            f" AND {DOANH_THU_SQL} "
            f"GROUP BY d.doi_tuong_key, d.ten_doi_tuong, d.nhom "
            f"ORDER BY sum(f.thanh_tien) DESC NULLS LAST, d.doi_tuong_key", None)
