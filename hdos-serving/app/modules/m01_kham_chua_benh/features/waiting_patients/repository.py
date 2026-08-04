"""Truy vấn /waiting-patients — hàng đợi chờ khám (kèm so_phut_cho), SILVER_DM."""

from ...common.repository import BaseKcbRepository


class WaitingPatientsRepository(BaseKcbRepository):
    def waiting_patients(self, page_size, offset, trang_thai, q_esc, ngay) -> tuple[list[dict], int]:
        src = self.silver_dm
        ngay_sql = f"DATE '{ngay}'" if ngay else "current_date"
        conds = [
            f"f.trang_thai_kham_id = {int(trang_thai)}",
            f"{self._ngay_dk_dm('f.time_dang_ky_kham')} = {ngay_sql}",
        ]
        if q_esc:
            conds.append(
                f"(lower(bn.ten_benh_nhan) LIKE lower('%{q_esc}%') "
                f"OR lower(bn.ma_benh_nhan) LIKE lower('%{q_esc}%'))")
        where = "WHERE " + " AND ".join(conds)
        frm = (
            f"FROM {src.table('dim_benh_nhan')} bn "
            f"LEFT JOIN {src.table('fact_kham_chua_benh')} f "
            f"       ON bn.ma_benh_nhan = f.benh_nhan_ma "
            f"LEFT JOIN {src.table('dim_trang_thai_kham')} tt "
            f"       ON tt.trang_thai_kham_id = f.trang_thai_kham_id "
            f"LEFT JOIN {src.table('dim_phong_ban')} pb "
            f"       ON pb.ma_phong_ban = f.ma_phong_ban ")
        # Đếm tổng và lấy trang chạy SONG SONG — xem `_dem_va_lay`.
        return self._dem_va_lay(frm, where, (
            f"SELECT f.so_kham_benh_id, "
            f"       bn.ma_benh_nhan, bn.ten_benh_nhan, "
            f"       f.trang_thai_kham_id, tt.trang_thai_kham_desc, "
            f"       pb.ten_phong_ban, f.time_dang_ky_kham, f.time_bat_dau_kham, "
            f"       {self._cho_phut_dm('f')} AS so_phut_cho "
            f"{frm}{where} "
            f"ORDER BY so_phut_cho DESC NULLS LAST, bn.ma_benh_nhan, f.so_kham_benh_id "
            f"OFFSET {offset} LIMIT {page_size}"))
