"""Truy vấn /patient-flow-steps — mỗi lượt gán BƯỚC HIỆN TẠI = mốc time_* xa nhất
đã đạt (cột có dữ liệu mà các cột sau đều null), rồi đếm theo bước.

CASE xét từ mốc CUỐI ngược lên đầu → dừng ở cột non-null đầu tiên = bước xa nhất.
`is not null` chạy được cả cột timestamp lẫn varchar nên không cần bọc ts() cho
các mốc; chỉ WHERE lọc ngày mới cần (dùng silver.ts()).
"""

from ...common.repository import BaseKcbRepository


class PatientFlowStepsRepository(BaseKcbRepository):
    def patient_flow_steps(self, ngay: str | None):
        src = self.silver
        where = f"WHERE date({src.ts('time_dang_ky_kham')}) = DATE '{ngay}' " if ngay else ""
        return self._q(
            f"WITH buoc AS ("
            f"    SELECT CASE "
            f"        WHEN time_hoan_thanh     IS NOT NULL THEN '10. Hoàn thành' "
            f"        WHEN time_xuat_thuoc     IS NOT NULL THEN '9. Xuất thuốc' "
            f"        WHEN time_thanh_toan     IS NOT NULL THEN '8. Thanh toán' "
            f"        WHEN time_ra_ylenh       IS NOT NULL THEN '7. Ra y lệnh' "
            f"        WHEN time_tra_ket_qua_xn IS NOT NULL THEN '6. Trả KQ XN' "
            f"        WHEN time_chay_may_xn    IS NOT NULL THEN '5. Chạy máy XN' "
            f"        WHEN time_lay_mau        IS NOT NULL THEN '4. Lấy mẫu' "
            f"        WHEN time_chi_dinh_cls   IS NOT NULL THEN '3. Chỉ định CLS' "
            f"        WHEN time_bat_dau_kham   IS NOT NULL THEN '2. Đang khám' "
            f"        WHEN time_dang_ky_kham   IS NOT NULL THEN '1. Đăng ký/Chờ khám' "
            f"        ELSE '0. Chưa xác định' END AS buoc "
            f"    FROM {src.table('fact_kham_chua_benh')} {where}"
            f") "
            f"SELECT buoc, count(*) AS so_luot, "
            f"       round(100.0 * count(*) / sum(count(*)) over (), 1) AS ty_le_pct "
            f"FROM buoc GROUP BY buoc "
            f"ORDER BY cast(split_part(buoc, '.', 1) AS integer)", [])
