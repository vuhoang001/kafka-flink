"""Envelope phân trang + cắt trang trong bộ nhớ, dùng chung cho các drawer drill-down.

Hai hàm cho HAI KIỂU nguồn, đừng dùng lẫn:

* `envelope` — khi đã phân trang DƯỚI SQL (OFFSET/LIMIT) và có `total` từ một câu
  COUNT riêng. Dùng cho /visits: `fact_kham_chua_benh` là bảng lớn nhất của luồng
  ingest, kéo trọn về rồi cắt ở Python là tự bắn vào chân.
* `paginate` — khi nguồn NHỎ và đã có sẵn trọn danh sách trong bộ nhớ. Dùng cho
  /bor-by-department (vài chục khoa) và /revenue-daily (kỳ mart ~115 ngày): thêm
  OFFSET/LIMIT vào SQL chỉ tốn một round-trip nữa mà không nhanh hơn, lại mất khả
  năng tính tổng hợp toàn kỳ trên cùng một tập.

Giống `m02/common/pagination.py` — cố ý song trùng để mỗi module đổi độc lập.
"""


def envelope(items, total, page, page_size, **extra) -> dict:
    return {
        "items": items,
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": (total + page_size - 1) // page_size if total else 0,
        **extra,
    }


def paginate(rows: list, page: int, page_size: int, **extra) -> dict:
    """Cắt trang một list đã có sẵn trong bộ nhớ rồi bọc envelope."""
    total = len(rows)
    start = (page - 1) * page_size
    return envelope(rows[start:start + page_size], total, page, page_size, **extra)
