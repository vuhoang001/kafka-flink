"""HTTP /ai/flags — thuần mock nên không qua repository/nguồn dữ liệu."""

from fastapi import APIRouter, Depends

from . import schemas
from .service import AiFlagsService

router = APIRouter()


def get_service() -> AiFlagsService:
    return AiFlagsService()


@router.get("/ai/flags", response_model=list[schemas.AiFlag])
def ai_flags(svc: AiFlagsService = Depends(get_service)):
    """Phim có AI flag — ưu tiên BS đọc. CÒN LÀ MOCK."""
    return svc.flags()
