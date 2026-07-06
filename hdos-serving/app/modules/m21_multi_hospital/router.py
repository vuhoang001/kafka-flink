from fastapi import APIRouter

from app.shared import data as shared
from . import data

router = APIRouter(prefix="/api/v1/m21", tags=["M21 · Multi-Hospital"])

_BENCH_KPIS = [
    ("ALOS (ngày)", "alos", "min"),
    ("BOR (%)", "bor", "target"),
    ("NPS", "nps", "max"),
    ("EBITDA Margin (%)", "margin", "max"),
    ("30d Readmission (%)", "readmission", "min"),
]


@router.get("/kpis")
def kpis():
    return data.KPIS


@router.get("/hospitals")
def hospitals():
    """Danh mục 5 bệnh viện — Central Command Center."""
    return shared.HOSPITALS


@router.get("/benchmarking")
def benchmarking():
    """Benchmarking KPI giữa 5 BV, đánh dấu best-in-class."""
    rows = []
    for label, field, mode in _BENCH_KPIS:
        values = {h["code"]: h[field] for h in shared.HOSPITALS}
        nums = [h[field] for h in shared.HOSPITALS]
        best_val = min(nums) if mode == "min" else max(nums)
        best = next(h["code"] for h in shared.HOSPITALS if h[field] == best_val)
        rows.append({"kpi": label, "values": values, "best": best})
    return rows


@router.get("/shared-services")
def shared_services():
    """Shared Services — tiết kiệm chi phí."""
    return data.SHARED_SERVICES


@router.get("/transfers")
def transfers():
    """Cross-Hospital Patient Transfer 30 ngày qua."""
    return data.TRANSFERS
