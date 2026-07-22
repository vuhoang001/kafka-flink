"""Truy vấn /max-waiting-by-day — mỗi ngày 1 lượt chờ dài nhất (trang_thai=1), SILVER_DM."""

from ...common.repository import BaseKcbRepository


class MaxWaitingByDayRepository(BaseKcbRepository):
    def latest_registration_date(self) -> str | None:
        r = self._q(
            f"SELECT max({self._ngay_dk_dm()}) AS d "
            f"FROM {self.silver_dm.table('fact_kham_chua_benh')}", None)
        return r[0]["d"] if r and r[0]["d"] else None

    def max_waiting_by_day(self, page_size, offset, from_d, to_d) -> tuple[list[dict], int]:
        src = self.silver_dm
        ngay_dm = self._ngay_dk_dm("time_dang_ky_kham")
        date_filters = []
        if from_d:
            date_filters.append(f"{ngay_dm} >= DATE '{from_d}'")
        if to_d:
            date_filters.append(f"{ngay_dm} <= DATE '{to_d}'")
        date_where = f" AND {' AND '.join(date_filters)}" if date_filters else ""

        total_rows = self._q(
            f"SELECT count(DISTINCT {ngay_dm}) AS total "
            f"FROM {src.table('fact_kham_chua_benh')} "
            f"WHERE trang_thai_kham_id = 1{date_where}", None)
        total = int(total_rows[0]["total"]) if total_rows and total_rows[0]["total"] else 0

        items = self._q(
            f"WITH base AS ("
            f"    SELECT bn.ma_benh_nhan, bn.ten_benh_nhan, pb.ten_phong_ban, "
            f"           tt.trang_thai_kham_desc, "
            f"           {self._ngay_dk_dm('f.time_dang_ky_kham')} AS ngay, "
            f"           {self._cho_phut_dm('f')} AS so_phut_cho "
            f"    FROM {src.table('dim_benh_nhan')} bn "
            f"    LEFT JOIN {src.table('fact_kham_chua_benh')} f "
            f"           ON bn.ma_benh_nhan = f.benh_nhan_ma "
            f"    LEFT JOIN {src.table('dim_trang_thai_kham')} tt "
            f"           ON tt.trang_thai_kham_id = f.trang_thai_kham_id "
            f"    LEFT JOIN {src.table('dim_phong_ban')} pb "
            f"           ON pb.ma_phong_ban = f.ma_phong_ban "
            f"    WHERE f.trang_thai_kham_id = 1{date_where} "
            f"), "
            f"ranked AS ("
            f"    SELECT *, ROW_NUMBER() OVER (PARTITION BY ngay ORDER BY so_phut_cho DESC) AS rn "
            f"    FROM base "
            f") "
            f"SELECT ma_benh_nhan, ten_benh_nhan, ten_phong_ban, trang_thai_kham_desc, ngay, so_phut_cho "
            f"FROM ranked WHERE rn = 1 "
            f"ORDER BY ngay ASC "
            f"OFFSET {offset} LIMIT {page_size}", [])
        return items, total
