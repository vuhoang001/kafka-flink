"""Business logic /revenue/hourly — biểu đồ doanh thu theo giờ trong ngày.

"AI FORECAST EOD" CỦA SPEC KHÔNG CÓ Ở ĐÂY. Chính cột ghi chú của spec xếp nó là
"hạng mục phân tích/dự báo riêng, ngoài phạm vi luồng nghiệp vụ đã chốt". Dự báo
cuối ngày là một mô hình ML trên chuỗi thời gian, không phải một phép cộng trên
mart — nhét một con số ngoại suy tuyến tính vào đây rồi gắn nhãn "AI" là điều tệ
nhất có thể làm: nó trông y hệt một dự báo thật.

Trả kèm `luy_ke` (doanh thu cộng dồn tới từng giờ) vì biểu đồ giờ cao điểm chỉ có
nghĩa khi đọc được cả hai chiều: cột cho thấy giờ nào đông, đường luỹ kế cho thấy
ngày đã đi được bao xa so với kế hoạch.
"""

from app.shared.tien import nhan_tien
from .repository import RevenueHourlyRepository

CHUA_DOC_DUOC = "chưa đọc được kho dữ liệu"


class RevenueHourlyService:
    def __init__(self, repo: RevenueHourlyRepository):
        self.repo = repo

    def hourly(self) -> dict:
        ngay = self.repo.ngay_bao_cao()
        if ngay is None:
            return {"items": [], "ngay": None, "nhan": CHUA_DOC_DUOC,
                    "tong": 0, "gio_cao_diem": None}
        rows = self.repo.theo_gio(ngay)
        if rows is None:
            return {"items": [], "ngay": self._iso(ngay), "nhan": CHUA_DOC_DUOC,
                    "tong": 0, "gio_cao_diem": None}

        # CẮT ĐUÔI RỖNG hai đầu, GIỮ khoảng rỗng ở giữa: bệnh viện không thu tiền
        # lúc 2h sáng nên 24 cột thì 16 cột phẳng và biểu đồ mất hết độ tương phản.
        # Nhưng giờ rỗng NẰM GIỮA hai giờ có thu là thông tin thật (nghỉ trưa) —
        # bỏ nó đi là làm phẳng một cái hố có ý nghĩa.
        co_tien = [i for i, r in enumerate(rows) if float(r["doanh_thu"] or 0) > 0]
        cua_so = rows[co_tien[0]:co_tien[-1] + 1] if co_tien else []

        luy_ke, items = 0.0, []
        for r in cua_so:
            v = float(r["doanh_thu"] or 0)
            luy_ke += v
            items.append({"time_key": r["time_key"], "gio": r["gio"],
                          "nhan_gio": f"{r['gio']}h", "khung_gio": r["khung_gio"],
                          "doanh_thu": v, "so_dong": r["so_dong"], "luy_ke": luy_ke})
        cao_diem = max(items, key=lambda x: x["doanh_thu"], default=None)
        return {
            "ngay": self._iso(ngay),
            "nhan": f"ngày {str(ngay)[6:]}/{str(ngay)[4:6]}"
                    + ("" if items else " · chưa thu đồng nào"),
            "items": items,
            "tong": luy_ke,
            "tong_nhan": nhan_tien(luy_ke),
            "gio_cao_diem": cao_diem["nhan_gio"] if cao_diem else None,
        }

    @staticmethod
    def _iso(ngay_key: int) -> str:
        s = str(ngay_key)
        return f"{s[:4]}-{s[4:6]}-{s[6:]}"
