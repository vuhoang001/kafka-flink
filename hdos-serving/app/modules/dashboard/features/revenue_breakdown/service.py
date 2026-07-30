"""Business logic /revenue-breakdown — cơ cấu doanh thu theo đối tượng thanh toán.

Tỷ lệ % được tính Ở ĐÂY khi nguồn không tự trả về (`ty_le_pct` chỉ có trong câu
silver — spec viết sẵn window function; mart partner chỉ có số tuyệt đối). Tính lại
từ `tong_doanh_thu` của chính danh sách vừa lấy, KHÔNG lấy tổng từ một truy vấn
khác: hai lượt truy vấn ở hai thời điểm khác nhau thì các phần trăm không cộng đủ
100% và biểu đồ tròn hở một góc.

Rơi về mock: `data.REVENUE_BREAKDOWN` chỉ có `actual_pct` (không có số tiền tuyệt
đối), nên khi rơi về mock thì `doanh_thu` = 0 và chỉ tỷ lệ có nghĩa. Cờ `nguon` là
"mock" để front-end nói rõ điều đó thay vì để người xem tưởng viện thu 0 đồng.
"""

from ... import data
from .repository import RevenueBreakdownRepository


class RevenueBreakdownService:
    def __init__(self, repo: RevenueBreakdownRepository):
        self.repo = repo

    def revenue_breakdown(self) -> dict:
        ket_qua = self.repo.theo_doi_tuong()
        rows, nguon = ket_qua["items"], ket_qua["nguon"]

        if not rows:
            return {
                "items": [{"ten_doi_tuong": b["source"], "doanh_thu": 0,
                           "ty_le_pct": b["actual_pct"]}
                          for b in data.REVENUE_BREAKDOWN],
                "tong_doanh_thu": 0,
                "nguon": "mock",
            }

        tong = sum(float(r["doanh_thu"] or 0) for r in rows)
        items = [
            {"ten_doi_tuong": r["ten_doi_tuong"],
             "doanh_thu": float(r["doanh_thu"] or 0),
             # Nguồn silver đã trả `ty_le_pct` theo đúng công thức spec; nguồn gold
             # thì chưa, tính bù tại đây.
             "ty_le_pct": (round(float(r["ty_le_pct"]), 1)
                           if r.get("ty_le_pct") is not None
                           else round(float(r["doanh_thu"] or 0) / tong * 100, 1) if tong else 0)}
            for r in rows
        ]
        return {"items": items, "tong_doanh_thu": tong, "nguon": nguon}
