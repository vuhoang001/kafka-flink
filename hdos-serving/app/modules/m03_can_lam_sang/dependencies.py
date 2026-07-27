"""Wiring (Dependency Injection) dùng chung cho mọi nghiệp vụ m03.

Bản sao có chủ đích của `m01/dependencies.py` và `m02/dependencies.py`: mỗi module
giữ seam riêng để đổi engine / nguồn độc lập (m03 đọc mart CLS của partner, sau này
chuyển dần sang silver luồng ingest), và để test một module không kéo theo module kia.
"""

from functools import lru_cache

from fastapi import Depends

from app.core.database import Database, TrinoDatabase
from app.core.sources import ClsSources, default_cls_sources


def get_database() -> Database:
    """Nguồn thực thi truy vấn. Override để đổi engine / tiêm bản giả khi test."""
    return TrinoDatabase()


@lru_cache
def get_sources() -> ClsSources:
    """Bộ nguồn m03 (đọc ENV 1 lần). Override để trỏ nguồn khác."""
    return default_cls_sources()


def service_provider(repo_cls, service_cls):
    """Trả một dependency dựng service của nghiệp vụ: service_cls(repo_cls(db, sources))."""

    def _get(
        db: Database = Depends(get_database),
        sources: ClsSources = Depends(get_sources),
    ):
        return service_cls(repo_cls(db, sources))

    return _get
