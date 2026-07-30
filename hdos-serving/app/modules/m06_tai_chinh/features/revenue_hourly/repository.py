"""Truy vấn /revenue/hourly — doanh thu theo khung giờ trong ngày báo cáo."""

from ...common.repository import DOANH_THU_SQL, BaseTaiChinhRepository


class RevenueHourlyRepository(BaseTaiChinhRepository):
    def theo_gio(self, ngay_key: int) -> list[dict] | None:
        """Doanh thu gom theo GIỜ của một ngày.

        ĐI TỪ `dim_time` VÀ LEFT JOIN sang fact: giờ không phát sinh đồng nào vẫn
        phải có cột 0 trên biểu đồ. Đi từ fact thì trục hoành nhảy cóc (7h → 10h)
        và người xem đọc thành "9h doanh thu bằng 8h" thay vì "9h không thu gì".

        Điều kiện ngày nằm trong mệnh đề ON, KHÔNG trong WHERE — đưa vào WHERE là
        LEFT JOIN thoái hoá thành INNER JOIN và mất đúng những giờ vừa nói.

        LỌC BỎ GIỜ ĐÊM RỖNG Ở SERVICE, không ở đây: repository trả đủ 24 giờ, việc
        cắt đuôi là quyết định hiển thị.
        """
        return self._q(
            f"SELECT CAST(t.time_key AS integer) AS time_key, "
            f"       CAST(t.gio AS integer) AS gio, t.khung_gio, "
            f"       coalesce(sum(f.thanh_tien), 0) AS doanh_thu, "
            f"       CAST(count(f.id_thu_ngan) AS integer) AS so_dong "
            f"FROM {self.t('dim_time')} t "
            f"LEFT JOIN {self.t('fact_thu_ngan')} f "
            f"  ON f.time_key = t.time_key "
            f" AND f.date_key = {ngay_key} "
            f" AND {DOANH_THU_SQL} "
            f"GROUP BY t.time_key, t.gio, t.khung_gio "
            f"ORDER BY t.gio", None)
