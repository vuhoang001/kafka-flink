"""Envelope phân trang dùng chung cho các nghiệp vụ drawer."""


def envelope(items, total, page, page_size, **extra) -> dict:
    return {
        "items": items,
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": (total + page_size - 1) // page_size if total else 0,
        **extra,
    }
