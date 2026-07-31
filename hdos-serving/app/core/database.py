"""Lớp trừu tượng NGUỒN THỰC THI truy vấn (query engine) — tách khỏi repository.

`Database` là interface (Protocol) chỉ gồm 2 thao tác đọc: `query` và `query_or`.
Repository chỉ phụ thuộc interface này, KHÔNG phụ thuộc trino trực tiếp — nhờ vậy
đổi engine (Trino → mock/DuckDB/…) hay viết bản giả để test chỉ là thay 1 class
inject qua Depends, không sửa repository.

`TrinoDatabase` là bản chạy thật, bọc `app.shared.trino_client` để GIỮ NGUYÊN
hành vi cũ: `query_or` gặp lỗi (Trino tắt / bảng chưa build / SQL sai) → trả
fallback + log, app demo không chết.

CACHE nằm trong `trino_client.query()`, KHÔNG ở đây — 21 file vẫn gọi thẳng
`trino_client` (m01, m03, m04, gold.py, …) chứ không đi qua class này, nên cache
đặt ở đây sẽ bỏ sót đúng những module đó. Xem docstring `app/shared/trino_client`.
"""

from typing import Any, Protocol

from app.shared import trino_client


class Database(Protocol):
    """Hợp đồng của một nguồn thực thi truy vấn đọc."""

    def query(self, sql: str) -> list[dict]:
        """Chạy SQL, trả list[dict] (mỗi dòng = {cột: giá trị}). Ném lỗi nếu fail."""
        ...

    def query_or(self, sql: str, fallback: Any) -> Any:
        """Như query() nhưng nuốt lỗi → trả `fallback`. Demo không chết."""
        ...


class TrinoDatabase:
    """Bản chạy thật — delegate sang trino_client (giữ nguyên hành vi query_or)."""

    def query(self, sql: str) -> list[dict]:
        return trino_client.query(sql)

    def query_or(self, sql: str, fallback: Any) -> Any:
        return trino_client.query_or(sql, fallback)
