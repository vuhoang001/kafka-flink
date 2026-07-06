from fastapi import APIRouter, HTTPException

from . import data

router = APIRouter(prefix="/api/v1/m14", tags=["M14 · Executive KPI"])


@router.get("/kpi-groups")
def kpi_groups():
    """20 KPI chiến lược, chia 4 nhóm A/B/C/D."""
    return data.KPI_GROUPS


@router.get("/kpi-groups/{group}")
def kpi_group(group: str):
    """Một nhóm KPI: clinical_quality / operational / financial / experience."""
    if group not in data.KPI_GROUPS:
        raise HTTPException(404, f"Nhóm không tồn tại. Chọn: {list(data.KPI_GROUPS)}")
    return data.KPI_GROUPS[group]
