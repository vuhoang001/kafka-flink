from fastapi import APIRouter

from app.shared import data as shared
from . import data

router = APIRouter(prefix="/api/v1/m19", tags=["M19 · Population Health"])


@router.get("/kpis")
def kpis():
    return data.KPIS


@router.get("/registries")
def registries():
    """8 Patient Registries."""
    return shared.REGISTRIES


@router.get("/risk-stratification")
def risk_stratification():
    """Risk Stratification — Registry ĐTĐ (4 tầng)."""
    return data.RISK_STRATIFICATION


@router.get("/preventive-care")
def preventive_care():
    """Preventive Care — tỷ lệ tầm soát."""
    return data.PREVENTIVE_CARE


@router.get("/epidemiology")
def epidemiology():
    """Giám sát dịch tễ + early warning."""
    return data.EPIDEMIOLOGY
