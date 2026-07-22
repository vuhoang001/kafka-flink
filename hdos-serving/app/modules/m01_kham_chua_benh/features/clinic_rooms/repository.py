"""Truy vấn /clinic-rooms — gom theo phòng ban từ polaris_silver.hdos_dm (mart partner)."""

from ...common.repository import BaseKcbRepository


class ClinicRoomsRepository(BaseKcbRepository):
    def clinic_rooms(self, ngay: str | None):
        src = self.polaris_silver
        ts_dk = src.ts("f.time_dang_ky_kham")
        ts_bd = src.ts("f.time_bat_dau_kham")
        where = f"WHERE date({ts_dk}) = DATE '{ngay}' " if ngay else ""
        cho_phut = f"date_diff('minute', {ts_dk}, {ts_bd})"
        return self._q(
            f"SELECT pb.ten_phong_ban AS room, "
            f"       CAST(round(1.0 * sum({cho_phut}) / count(*)) AS integer) AS wait_minutes, "
            f"       count(DISTINCT f.benh_nhan_ma) AS waiting_patients "
            f"FROM {src.table('fact_kham_chua_benh')} f "
            f"JOIN {src.table('dim_phong_ban')} pb ON pb.ma_phong_ban = f.ma_phong_ban "
            f"{where}"
            f"GROUP BY pb.ma_phong_ban, pb.ten_phong_ban "
            f"ORDER BY count(*) DESC", None)
