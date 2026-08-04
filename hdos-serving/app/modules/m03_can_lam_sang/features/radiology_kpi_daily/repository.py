"""Truy vấn /radiology/kpi-daily — chuỗi ngày để FE vẽ biểu đồ xu hướng CĐHA.

ĐỌC SILVER, KHÔNG đọc `mart_radiology_kpi` của partner nữa (đổi 27/07/2026):
mart partner đóng băng ở 2026-06-03 và không ai đổ tiếp, nên biểu đồ đứng im bất
kể luồng ingest của ta chạy thế nào — reset dữ liệu bao nhiêu lần cũng không nhúc
nhích, vì seed chỉ ghi vào silver. Trong khi đó phần còn lại của màn hình đã đọc
silver, tức một màn hình hiển thị hai mốc thời gian cách nhau gần 2 tháng mà
không có dấu hiệu nào báo.

Đây là endpoint `*/kpi-daily` DUY NHẤT còn lại; `/lab/kpi-daily` đã bỏ ngày
27/07/2026 khi front-end bỏ biểu đồ xu hướng xét nghiệm.

GIỮ NGUYÊN TÊN CỘT (`date_key`, `so_ca_cdha`, `phut_tra_kq_tb`) — hợp đồng API
không đổi.

`phut_tra_kq_tb` đo từ CHỈ ĐỊNH → TRẢ KẾT QUẢ, khác TAT xét nghiệm (tính từ lúc
lấy mẫu): với CĐHA thì hàng chờ tới lượt chụp chính là thứ phòng phải điều phối
nên được tính vào. Giống hệt cách `radiology_kpis.tat_ct()` tính, để card và biểu
đồ không nói hai con số khác nhau.
"""

from ...common.repository import BaseClsRepository


class RadiologyKpiDailyRepository(BaseClsRepository):
    def daily(self, limit: int) -> list[dict]:
        return self._q(
            f"SELECT date({self.ts('t_chi_dinh')}) AS date_key, "
            f"       CAST(count(*) AS integer) AS so_ca_cdha, "
            # Chỉ lấy trung bình trên ca ĐÃ trả kết quả thật — xem `da_xay_ra`.
            f"       round(avg(CASE WHEN {self.da_xay_ra('t_tra_kq')} "
            f"                      THEN date_diff('minute', {self.ts('t_chi_dinh')}, "
            f"                                     {self.ts('t_tra_kq')}) END), 1) "
            f"           AS phut_tra_kq_tb "
            f"FROM {self.t('fact_cdha')} "
            f"GROUP BY date({self.ts('t_chi_dinh')}) "
            f"ORDER BY 1 DESC LIMIT {limit}", [])
