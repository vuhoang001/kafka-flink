"""Truy vấn /silver/kpis — tính thẳng từ iceberg.hdos_silver.fact_kham_chua_benh.

Không truyền `ngay` ⇒ lọc HÔM NAY (`_ngay_bao_cao_silver`), cùng ngày với card
"Dữ liệu bệnh nhân theo phòng khám" để hai widget trên cùng màn M01 không bao giờ
nói về hai ngày khác nhau.

Cột `ngay` trả `current_date` chứ KHÔNG phải `max(date(time_dang_ky_kham))`: ngày
chưa có ca nào thì `max(...)` ra NULL và nhãn "ngày __" trống trơn, trong khi cái
cần nói vẫn là "hôm nay, 0 lượt".
"""

from ...common.repository import BaseKcbRepository


class SilverKpisRepository(BaseKcbRepository):
    def silver_kpis(self, ngay: str | None):
        ngay_sql = f"DATE '{ngay}'" if ngay else self._ngay_bao_cao_silver
        where = f"WHERE date(time_dang_ky_kham) = {ngay_sql}"
        cp = self._cho_phut_silver
        return self._q(
            f"SELECT {ngay_sql}                        AS ngay, "
            f"       count(*)                          AS tong_luot_kham, "
            f"       round(avg({cp}))                  AS cho_kham_tb, "
            f"       max({cp})                         AS cho_max, "
            f"       count_if(is_ca_cap_cuu)           AS cap_cuu "
            f"FROM {self.silver.table('fact_kham_chua_benh')} {where}", None)
