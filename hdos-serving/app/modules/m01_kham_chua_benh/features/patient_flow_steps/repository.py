"""Truy vấn /patient-flow-steps — mỗi lượt gán BƯỚC HIỆN TẠI = mốc time_* xa nhất
đã đạt (cột có dữ liệu mà các cột sau đều null), rồi đếm theo bước.

CASE xét từ mốc CUỐI ngược lên đầu → dừng ở cột non-null đầu tiên = bước xa nhất.
`is not null` chạy được cả cột timestamp lẫn varchar nên không cần bọc ts() cho
các mốc; chỉ WHERE lọc ngày mới cần (dùng silver.ts()).

Group thêm theo `trang_thai_kham_id` (mỗi dòng = 1 cặp trạng thái × bước) và nhận
bộ lọc `trang_thai` để chỉ tính một trạng thái khám.
"""

from ...common.repository import BaseKcbRepository


class PatientFlowStepsRepository(BaseKcbRepository):
    def patient_flow_steps(self, ngay: str | None, trang_thai: int | None = None):
        src = self.silver
        conds = []
        if ngay:
            conds.append(f"date({src.ts('time_dang_ky_kham')}) = DATE '{ngay}'")
        if trang_thai is not None:
            conds.append(f"trang_thai_kham_id = {int(trang_thai)}")
        where = ("WHERE " + " AND ".join(conds)) if conds else ""
        return self._q(
            f"WITH buoc AS ("
            f"    SELECT trang_thai_kham_id, CASE "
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
            f"SELECT trang_thai_kham_id, buoc, count(*) AS so_luot, "
            f"       round(100.0 * count(*) / sum(count(*)) over (), 1) AS ty_le_pct "
            f"FROM buoc GROUP BY trang_thai_kham_id, buoc "
            f"ORDER BY trang_thai_kham_id, cast(split_part(buoc, '.', 1) AS integer)", [])
