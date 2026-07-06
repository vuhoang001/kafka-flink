from fastapi import APIRouter

from . import data

router = APIRouter(prefix="/api/v1/m10", tags=["M10 · Chất lượng & ATBN"])


@router.get("/kpis")
def kpis():
    return data.KPIS


@router.get("/byt-criteria")
def byt_criteria():
    """83 tiêu chí BYT — top cần cải thiện."""
    return data.BYT_CRITERIA


@router.get("/hai")
def hai():
    """Kiểm soát nhiễm khuẩn HAI."""
    return {"metrics": data.HAI_METRICS, "note": data.HAI_NOTE}


@router.get("/incidents")
def incidents():
    """Sự cố y khoa & near-miss 30 ngày qua."""
    return data.INCIDENTS
