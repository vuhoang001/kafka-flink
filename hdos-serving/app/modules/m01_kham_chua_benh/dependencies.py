"""Wiring (Dependency Injection) dùng chung cho mọi nghiệp vụ m01.

`get_database` / `get_sources` là seam để đổi engine/nguồn 1 chỗ. `service_provider`
là helper dựng nhanh 1 dependency trả service của một nghiệp vụ từ (repo_cls,
service_cls) — mỗi feature router chỉ cần 1 dòng.
"""

from functools import lru_cache

from fastapi import Depends

from app.core.database import Database, TrinoDatabase
from app.core.sources import KcbSources, default_kcb_sources


def get_database() -> Database:
    """Nguồn thực thi truy vấn. Override để đổi engine / tiêm bản giả khi test."""
    return TrinoDatabase()


@lru_cache
def get_sources() -> KcbSources:
    """Bộ nguồn m01 (đọc ENV 1 lần). Override để trỏ nguồn khác."""
    return default_kcb_sources()


def service_provider(repo_cls, service_cls):
    """Trả một dependency dựng service của nghiệp vụ: service_cls(repo_cls(db, sources))."""

    def _get(
        db: Database = Depends(get_database),
        sources: KcbSources = Depends(get_sources),
    ):
        return service_cls(repo_cls(db, sources))

    return _get
