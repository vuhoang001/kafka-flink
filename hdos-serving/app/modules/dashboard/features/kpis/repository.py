"""Truy vấn cho /kpis — kế thừa toàn bộ từ base, không có câu riêng.

Cả 5 số của 4 card đều dùng truy vấn nền của `BaseExecutiveRepository`, và đó là
CÓ CHỦ Ý: mỗi số đều có một drawer drill-down mở ra từ chính card đó
(/visits · /revenue-daily · /inpatients · /bor-by-department), nên card và drawer
phải đọc cùng một câu. Viết câu riêng ở đây là mở đường cho tile nói một số mà
drawer cộng ra số khác.

  card "Lượt khám hôm nay" ↔ luot_kham()        ↔ drawer /visits
  card "Doanh thu"         ↔ doanh_thu()        ↔ drawer /revenue-daily
  card "BN nội trú"        ↔ noi_tru()          ↔ drawer /inpatients
  card "BOR toàn viện"     ↔ bed_occupancy()    ↔ drawer /bor-by-department
"""

from ...common.repository import BaseExecutiveRepository


class KpisRepository(BaseExecutiveRepository):
    pass
