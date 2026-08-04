"""Business logic /revenue-breakdown — cơ cấu doanh thu theo đối tượng thanh toán.

Tỷ lệ % được tính Ở ĐÂY khi nguồn không tự trả về (`ty_le_pct` chỉ có trong câu
silver — spec viết sẵn window function; mart partner chỉ có số tuyệt đối). Tính lại
từ `tong_doanh_thu` của chính danh sách vừa lấy, KHÔNG lấy tổng từ một truy vấn
khác: hai lượt truy vấn ở hai thời điểm khác nhau thì các phần trăm không cộng đủ
100% và biểu đồ tròn hở một góc.

KHÔNG CÒN ĐƯỜNG RƠI VỀ MOCK (04/08/2026). Trước đây không có dòng nào thì trả
`data.REVENUE_BREAKDOWN` với tiền = 0 nhưng giữ tỷ lệ mock, và biểu đồ tròn vẫn vẽ
đủ lát — xem chú thích tại chỗ. Nay rỗng là rỗng.
"""

from .repository import RevenueBreakdownRepository


class RevenueBreakdownService:
    def __init__(self, repo: RevenueBreakdownRepository):
        self.repo = repo

    def revenue_breakdown(self) -> dict:
        ket_qua = self.repo.theo_doi_tuong()
        rows, nguon = ket_qua["items"], ket_qua["nguon"]

        if not rows:
            # RỖNG THẬT, KHÔNG DỰNG TỶ LỆ MOCK (04/08/2026).
            #
            # Bản trước trả `data.REVENUE_BREAKDOWN` với `doanh_thu = 0` nhưng GIỮ
            # `actual_pct` của mock, cậy vào cờ `nguon: "mock"` để front-end nói rõ.
            # Cái giá thật: biểu đồ tròn vẫn vẽ đủ 4 lát 62/30/7/1% — mắt đọc hình
            # trước khi đọc nhãn, nên màn hình trông y như đang có cơ cấu doanh thu
            # trong khi kho rỗng. Đúng khiếu nại "xoá hết rồi mà vẫn còn doanh thu".
            #
            # Cùng lập luận với `GOLD_FALLBACK` ở `dashboard/common/repository.py`:
            # không có dữ liệu thì phải TRỐNG, để phân biệt được với có dữ liệu.
            return {"items": [], "tong_doanh_thu": 0, "nguon": nguon}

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
