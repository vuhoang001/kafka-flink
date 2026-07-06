from fastapi import APIRouter

from . import data

router = APIRouter(prefix="/api/v1/m03", tags=["M03 · Cận lâm sàng (XN + CĐHA)"])


@router.get("/lab/kpis")
def lab_kpis():
    return data.LAB_KPIS


@router.get("/lab/critical-values")
def critical_values():
    """Critical Values cần xác nhận trong 30 phút."""
    return data.CRITICAL_VALUES


@router.get("/lab/tat")
def tat():
    """TAT theo loại xét nghiệm (phút)."""
    return data.TAT_BY_TYPE


@router.get("/lab/sample-pipeline")
def sample_pipeline():
    """Trạng thái mẫu realtime + chỉ số chất lượng mẫu."""
    return {"stages": data.SAMPLE_PIPELINE, **data.SAMPLE_QUALITY}


@router.get("/radiology/kpis")
def rad_kpis():
    return data.RAD_KPIS


@router.get("/radiology/orders")
def imaging_orders():
    """Chỉ định CĐHA đang xử lý."""
    return data.IMAGING_ORDERS


@router.get("/ai/kpis")
def ai_kpis():
    return data.AI_KPIS


@router.get("/ai/flags")
def ai_flags():
    """Phim có AI flag — ưu tiên BS đọc."""
    return data.AI_FLAGS
