"""FOXAI HDOS — Mock Serving API.

Dữ liệu mẫu demo cho toàn bộ bảng/biểu đồ của app HDOS v3.0,
tổ chức theo từng module (M01–M21 + Executive Dashboard).

Chạy:  uvicorn app.main:app --reload --port 8000
Docs:  http://localhost:8000/docs
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.modules.dashboard import router as dashboard
from app.modules.ingest import router as ingest
from app.modules.m01_kham_chua_benh import router as m01
from app.modules.m02_giuong_noi_tru import router as m02
from app.modules.m03_can_lam_sang import router as m03
from app.modules.m04_phau_thuat_gay_me import router as m04
from app.modules.m05_ai_lam_sang import router as m05
from app.modules.m06_tai_chinh import router as m06
from app.modules.m07_chuoi_cung_ung import router as m07
from app.modules.m08_tai_san_thiet_bi import router as m08
from app.modules.m09_nhan_su import router as m09
from app.modules.m10_chat_luong_atbn import router as m10
from app.modules.m11_ems import router as m11
from app.modules.m12_patient_journey import router as m12
from app.modules.m13_ecosystem import router as m13
from app.modules.m14_executive_kpi import router as m14
from app.modules.m15_ai_chatbot import router as m15
from app.modules.m16_runbook import router as m16
from app.modules.m17_digital_twin import router as m17
from app.modules.m18_clinical_pathway import router as m18
from app.modules.m19_population_health import router as m19
from app.modules.m20_research import router as m20
from app.modules.m21_multi_hospital import router as m21

app = FastAPI(
    title="FOXAI HDOS Serving API",
    description="Mock API phục vụ dữ liệu demo cho HDOS v3.0 (21 module + Executive Dashboard)",
    version="0.1.0",
)

# Cho phép HTML tĩnh (file:// hoặc host khác) gọi thẳng API demo
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

for r in (dashboard, m01, m02, m03, m04, m05, m06, m07, m08, m09, m10,
          m11, m12, m13, m14, m15, m16, m17, m18, m19, m20, m21, ingest):
    app.include_router(r.router)


@app.get("/", tags=["Health"])
def root():
    return {"service": "FOXAI HDOS Serving API", "version": "0.1.0", "docs": "/docs"}


@app.get("/health", tags=["Health"])
def health():
    return {"status": "ok"}
