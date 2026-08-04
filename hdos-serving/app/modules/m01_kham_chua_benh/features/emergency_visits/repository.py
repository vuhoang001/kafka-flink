"""Truy vấn /emergency-visits — ca cấp cứu (is_ca_cap_cuu=true), SILVER_DM."""

from ...common.repository import BaseKcbRepository


class EmergencyVisitsRepository(BaseKcbRepository):
    def emergency_visits(self, page_size, offset, trang_thai, ngay) -> tuple[list[dict], int]:
        src = self.silver_dm
        ngay_sql = f"DATE '{ngay}'" if ngay else "current_date"
        conds = [
            "f.is_ca_cap_cuu = true",
            "f.trang_thai_kham_id IS NOT NULL",
            f"{self._ngay_dk_dm('f.time_dang_ky_kham')} = {ngay_sql}",
        ]
        if trang_thai is not None:
            conds.append(f"f.trang_thai_kham_id = {int(trang_thai)}")
        where = "WHERE " + " AND ".join(conds)
        frm = (
            f"FROM {src.table('fact_kham_chua_benh')} f "
            f"LEFT JOIN {src.table('dim_trang_thai_kham')} tt "
            f"       ON tt.trang_thai_kham_id = f.trang_thai_kham_id "
            f"LEFT JOIN {src.table('dim_phong_ban')} pb "
            f"       ON pb.ma_phong_ban = f.ma_phong_ban ")
        # so_phut_cho = time_bat_dau_kham − time_dang_ky_kham; chưa vào khám
        # (time_bat_dau_kham NULL) → đếm tới current_timestamp = số phút đang chờ.
        so_phut_cho = (
            f"date_diff('minute', {src.ts('f.time_dang_ky_kham')}, "
            f"COALESCE({src.ts('f.time_bat_dau_kham')}, current_timestamp))")
        # Đếm tổng và lấy trang chạy SONG SONG — xem `_dem_va_lay`.
        return self._dem_va_lay(frm, where, (
            f"SELECT f.so_kham_benh_id, "
            f"       f.benh_nhan_ma AS ma_benh_nhan, f.benh_nhan_ten AS ten_benh_nhan, "
            f"       f.trang_thai_kham_id, tt.trang_thai_kham_desc, "
            f"       pb.ten_phong_ban, f.time_dang_ky_kham, f.time_bat_dau_kham, "
            f"       {so_phut_cho} AS so_phut_cho "
            f"{frm}{where} "
            f"ORDER BY f.time_dang_ky_kham DESC, f.so_kham_benh_id "
            f"OFFSET {offset} LIMIT {page_size}"))
