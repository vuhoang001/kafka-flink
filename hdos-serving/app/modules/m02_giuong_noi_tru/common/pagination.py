"""Envelope phân trang + cắt trang trong bộ nhớ, dùng chung cho các drawer m02.

Khác m01 ở chỗ có thêm `paginate`: nguồn của m02 nhỏ (13 khoa nội trú, 14 ngày
census) nên các nghiệp vụ này lấy trọn danh sách rồi cắt trang tại chỗ — thêm
OFFSET/LIMIT vào SQL chỉ tốn một round-trip nữa mà không nhanh hơn. Nghiệp vụ nào
nguồn lớn thì vẫn phân trang dưới SQL rồi gọi thẳng `envelope`.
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
