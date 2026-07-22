"""Truy vấn /emergency-unassigned — ca cấp cứu chưa phân công bác sĩ, SILVER.

Điều kiện CỐ ĐỊNH: is_ca_cap_cuu = true AND is_phan_cong_kcb = false. Lọc theo tên/
mã bệnh nhân (q), phân trang. so_phut_cho = date_diff(đăng ký, bắt đầu) — NULL nếu
chưa vào khám.
"""

from ...common.repository import BaseKcbRepository


class EmergencyUnassignedRepository(BaseKcbRepository):
    def emergency_unassigned(self, page_size, offset, q_esc) -> tuple[list[dict], int]:
        src = self.silver
        conds = ["is_ca_cap_cuu = true", "is_phan_cong_kcb = false"]
        if q_esc:
            conds.append(
                f"(lower(benh_nhan_ten) LIKE lower('%{q_esc}%') "
                f"OR lower(benh_nhan_ma) LIKE lower('%{q_esc}%'))")
        where = "WHERE " + " AND ".join(conds)
        frm = f"FROM {src.table('fact_kham_chua_benh')} "
        total = self._count(frm, where)

        so_phut_cho = f"date_diff('minute', {src.ts('time_dang_ky_kham')}, {src.ts('time_bat_dau_kham')})"
        items = self._q(
            f"SELECT so_kham_benh_id, benh_nhan_ma, benh_nhan_ten, ma_nhan_vien, "
            f"       {so_phut_cho} AS so_phut_cho, time_dang_ky_kham, time_bat_dau_kham "
            f"{frm}{where} "
            f"ORDER BY time_dang_ky_kham DESC, so_kham_benh_id "
            f"OFFSET {offset} LIMIT {page_size}", [])
        return items, total
