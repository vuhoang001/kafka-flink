"""Wiring (Dependency Injection) dùng chung cho mọi nghiệp vụ m07.

Bản sao có chủ đích của `m04/dependencies.py`: mỗi module giữ seam riêng để đổi
engine / nguồn độc lập, và để test một module không kéo theo module kia.
"""

from functools import lru_cache

from fastapi import Depends

from app.core.database import Database, TrinoDatabase
from app.core.sources import ChuoiCungUngSources, default_chuoi_cung_ung_sources


def get_database() -> Database:
    """Nguồn thực thi truy vấn. Override để đổi engine / tiêm bản giả khi test."""
    return TrinoDatabase()


@lru_cache
def get_sources() -> ChuoiCungUngSources:
    """Bộ nguồn m07 (đọc ENV 1 lần). Override để trỏ nguồn khác."""
    return default_chuoi_cung_ung_sources()


def service_provider(repo_cls, service_cls):
    """Trả một dependency dựng service của nghiệp vụ: service_cls(repo_cls(db, sources))."""

    def _get(
        db: Database = Depends(get_database),
        sources: ChuoiCungUngSources = Depends(get_sources),
    ):
        return service_cls(repo_cls(db, sources))

    return _get
