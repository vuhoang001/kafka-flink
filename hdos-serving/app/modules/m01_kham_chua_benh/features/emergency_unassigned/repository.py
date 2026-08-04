"""Truy vấn /emergency-unassigned — ca cấp cứu chưa phân công bác sĩ, SILVER.

Điều kiện CỐ ĐỊNH: is_ca_cap_cuu = true AND is_phan_cong_kcb = false, và chỉ lấy
lượt đăng ký TRONG NGÀY HÔM NAY (date(time_dang_ky_kham) = current_date) — đây là
màn hình điều phối trực, ca chưa phân công của hôm qua không còn ý nghĩa xử lý.
Lọc theo tên/mã bệnh nhân (q), phân trang.

Ca CHƯA phân công ⇒ chưa vào khám (time_bat_dau_kham NULL, ma_nhan_vien NULL). Nên
so_phut_cho = số phút CHỜ TỚI HIỆN TẠI = date_diff(đăng ký, COALESCE(bắt đầu,
current_timestamp)) — vẫn ra số phút đã chờ thay vì NULL.
"""

from ...common.repository import BaseKcbRepository


class EmergencyUnassignedRepository(BaseKcbRepository):
    def emergency_unassigned(self, page_size, offset, q_esc) -> tuple[list[dict], int]:
        src = self.silver
        conds = [
            "is_ca_cap_cuu = true",
            "is_phan_cong_kcb = false",
            f"date({src.ts('time_dang_ky_kham')}) = current_date",
        ]
        if q_esc:
            conds.append(
                f"(lower(benh_nhan_ten) LIKE lower('%{q_esc}%') "
                f"OR lower(benh_nhan_ma) LIKE lower('%{q_esc}%'))")
        where = "WHERE " + " AND ".join(conds)
        frm = f"FROM {src.table('fact_kham_chua_benh')} "
        so_phut_cho = (
            f"date_diff('minute', {src.ts('time_dang_ky_kham')}, "
            f"COALESCE({src.ts('time_bat_dau_kham')}, current_timestamp))")
        # Đếm tổng và lấy trang chạy SONG SONG — xem `_dem_va_lay`.
        return self._dem_va_lay(frm, where, (
            f"SELECT so_kham_benh_id, benh_nhan_ma, benh_nhan_ten, ma_nhan_vien, "
            f"       {so_phut_cho} AS so_phut_cho, time_dang_ky_kham, time_bat_dau_kham "
            f"{frm}{where} "
            f"ORDER BY time_dang_ky_kham DESC, so_kham_benh_id "
            f"OFFSET {offset} LIMIT {page_size}"))
