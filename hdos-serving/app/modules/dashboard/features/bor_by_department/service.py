"""Business logic /bor-by-department — BOR từng khoa, lọc & sắp xếp, kèm tổng toàn viện.

Tổng hợp (`bor_toan_vien`, `tong_giuong`, `tong_dang_dung`) tính trên TOÀN BỘ khoa
nội trú, KHÔNG theo filter — cùng nguyên tắc `m02/features/bor_by_department`.

BOR đi qua `gold.with_bor` (chặn chia 0, kẹp trần 100%) và `gold.bor_toan_vien`, đúng
hai hàm mà card KPI và biểu đồ dùng, nên ba chỗ không thể lệch công thức.

Lọc bằng Python: danh mục khoa nội trú chỉ vài chục dòng, đẩy WHERE động xuống SQL
chỉ tốn thêm một round-trip mà không nhanh hơn — và nếu lọc dưới SQL thì phần tổng
hợp toàn viện lại phải hỏi thêm một câu nữa, mở đường cho hai con số lệch nhau.
"""

from app.shared import gold

from ...common.departments import dept_type
from ...common.pagination import paginate
from ...common.status import bor_row_status
from .repository import BorByDepartmentRepository

# Mặc định `bor`: khoa căng nhất lên đầu — đó là câu hỏi người ta mở drawer để trả lời.
#
# MỖI KIỂU SẮP XẾP PHẢI CÓ TIÊU CHÍ PHỤ (03/08/2026). Trước đó mỗi khoá chỉ có MỘT
# tiêu chí, các khoa bằng điểm giữ nguyên thứ tự nguồn (`bed_occupancy()` trả về theo
# BOR giảm dần). Hệ quả người dùng thấy: chọn "Còn trống nhiều nhất" ra Trống
# 2·2·2·1·1·0 đúng, nhưng cột Tỷ lệ sử dụng cạnh nó là 86 · 80 · 67 · 88 · 83 · 100 —
# nhảy lung tung, đọc như bảng chưa được sắp.
#
# "Trống" và "Tỷ lệ sử dụng" NGƯỢC CHIỀU nhau (trống nhiều ⇒ tỷ lệ thấp) nên không
# thể cho cả hai cột cùng liền mạch; chọn tiêu chí phụ theo đúng chiều của tiêu chí
# chính để trong mỗi nhóm bằng điểm, cột kia cũng đi một chiều:
#   free  ↓  → tỷ lệ ↑   (trống bằng nhau thì khoa nhàn hơn lên trước)
#   bor   ↓  → trống ↑   (cùng tỷ lệ thì khoa còn ít giường trống là căng hơn)
#   beds/occupied ↓ → bor ↓
# `name` chốt cuối ở mọi khoá: hai khoa trùng hết mọi số vẫn phải ra thứ tự CỐ ĐỊNH,
# không thì đổi trang hay đổi bộ lọc là hàng nhảy chỗ.
SORTS = {
    "bor": lambda r: (-r["bor_pct"], r["free"], r["name"]),
    "free": lambda r: (-r["free"], r["bor_pct"], r["name"]),
    "beds": lambda r: (-r["beds"], -r["bor_pct"], r["name"]),
    "occupied": lambda r: (-r["occupied"], -r["bor_pct"], r["name"]),
    "name": lambda r: (r["name"],),
}


class BorByDepartmentService:
    def __init__(self, repo: BorByDepartmentRepository):
        self.repo = repo

    def bor_by_department(self, page, page_size, q, type, min_bor, max_bor, sort) -> dict:
        depts = gold.with_bor(
            [{**d, "type": d.get("type") or dept_type(d.get("name"))}
             for d in self.repo.bed_occupancy()]
        )
        rows = [
            {**d,
             # Khoa kê giường tạm có thể occupied > beds → giường trống âm là vô
             # nghĩa, kẹp về 0 (bor_pct đã được with_bor kẹp trần 100%).
             "free": max((d.get("beds") or 0) - (d.get("occupied") or 0), 0),
             "status": bor_row_status(d["bor_pct"])}
            for d in depts
        ]

        tong_giuong = sum(d.get("beds") or 0 for d in depts)
        tong_dung = sum(d.get("occupied") or 0 for d in depts)

        if q:
            needle = q.lower()
            rows = [r for r in rows if needle in r["name"].lower()]
        if type:
            rows = [r for r in rows if r["type"] == type.lower()]
        if min_bor is not None:
            rows = [r for r in rows if r["bor_pct"] >= min_bor]
        if max_bor is not None:
            rows = [r for r in rows if r["bor_pct"] <= max_bor]
        rows.sort(key=SORTS.get(sort, SORTS["bor"]))

        return paginate(
            rows, page, page_size,
            bor_toan_vien=gold.bor_toan_vien(depts),
            tong_giuong=tong_giuong,
            tong_dang_dung=tong_dung,
            tong_trong=max(tong_giuong - tong_dung, 0),
            so_khoa=len(depts),
            nguon="silver",
        )
