"""Truy vấn /patients-in-exam — SILVER_DM, join dim_benh_nhan × fact × dim."""

from ...common.repository import BaseKcbRepository


class PatientsInExamRepository(BaseKcbRepository):
    def patients_in_exam(self, page_size, offset, trang_thai, q_esc, ngay) -> tuple[list[dict], int]:
        src = self.silver_dm
        ngay_sql = f"DATE '{ngay}'" if ngay else "current_date"
        conds = [
            "f.trang_thai_kham_id IS NOT NULL",
            f"{self._ngay_dk_dm('f.time_dang_ky_kham')} = {ngay_sql}",
        ]
        if trang_thai is not None:
            conds.append(f"f.trang_thai_kham_id = {int(trang_thai)}")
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
            f"       pb.ten_phong_ban, f.time_dang_ky_kham, f.time_bat_dau_kham "
            f"{frm}{where} "
            f"ORDER BY bn.ma_benh_nhan, f.so_kham_benh_id "
            f"OFFSET {offset} LIMIT {page_size}"))
