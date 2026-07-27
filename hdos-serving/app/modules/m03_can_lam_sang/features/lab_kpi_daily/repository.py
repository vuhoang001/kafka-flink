"""Truy vấn /lab/kpi-daily — chuỗi ngày để FE vẽ biểu đồ xu hướng xét nghiệm.

ĐỌC SILVER, KHÔNG đọc `mart_lab_kpi` của partner nữa (đổi 27/07/2026).

Vì sao đổi: mart partner dừng ở 2026-06-03 và không ai đổ tiếp, nên biểu đồ
"Xu hướng xét nghiệm theo ngày" đứng im ở 05/05–03/06 bất kể luồng ingest của ta
chạy thế nào — reset dữ liệu bao nhiêu lần cũng không nhúc nhích, vì seed chỉ ghi
vào silver. Cùng lúc đó 8 widget còn lại của M03 đã đọc silver, nên một màn hình
hiển thị hai mốc thời gian cách nhau gần 2 tháng mà không có dấu hiệu nào báo.
Cột `tat_phut_tb` bên mart cũng NULL toàn bộ 117 dòng → nút "TAT" của widget luôn
trống.

GIỮ NGUYÊN TÊN CỘT (`date_key`, `so_xet_nghiem`, `tat_phut_tb`) để hợp đồng API
không đổi — front-end đang parse đúng ba tên này.

TAT ở đây LOẠI VI SINH ra, có chủ ý: nuôi cấy mất 24–72 GIỜ trong khi huyết học
tính bằng phút. Gộp chung thì trung bình mỗi ngày nhảy 200'→1500' chỉ vì hôm đó
có mấy ca cấy trả kết quả — một đường không đọc được gì. Vi sinh cũng là nhóm
DUY NHẤT không có `tat_tieu_chuan_phut`, nên loại nó ra đồng nghĩa "TAT của các
nhóm có chuẩn để so".
"""

from ...common.repository import NHOM_VI_SINH, BaseClsRepository


class LabKpiDailyRepository(BaseClsRepository):
    def daily(self, limit: int) -> list[dict]:
        return self._q(
            f"SELECT date({self.ts('f.t_chi_dinh')}) AS date_key, "
            f"       CAST(count(*) AS integer) AS so_xet_nghiem, "
            f"       round(avg(CASE WHEN f.t_tra_kq IS NOT NULL "
            f"                       AND n.ten_nhom_xn <> '{NHOM_VI_SINH}' "
            f"                      THEN date_diff('minute', {self.ts('f.t_lay_mau')}, "
            f"                                     {self.ts('f.t_tra_kq')}) END), 1) "
            f"           AS tat_phut_tb "
            f"FROM {self.t('fact_ket_qua_xn')} f "
            # ⚠️ f.ma_xn ↔ x.ma_dv_xn — lệch tên (xem common/repository.py).
            f"LEFT JOIN {self.t('dim_xet_nghiem')} x ON x.ma_dv_xn = f.ma_xn "
            f"LEFT JOIN {self.t('dim_nhom_xn')} n ON n.ma_nhom_xn = x.ma_nhom_xn "
            f"GROUP BY date({self.ts('f.t_chi_dinh')}) "
            f"ORDER BY 1 DESC LIMIT {limit}", [])
