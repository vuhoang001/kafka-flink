from fastapi import APIRouter, HTTPException, Query

from app.shared import data as shared
from app.shared import gold
from . import data
from app.shared.trino_client import query_or

router = APIRouter(prefix="/api/v1/m02", tags=["M02 · Giường & Nội trú"])


@router.get("/kpis")
def kpis():
    """BOR + giường đang dùng + LOS: số thật. Sepsis/dự báo xuất viện giữ mock
    (HIS không có NEWS2 và cũng chưa có model dự báo)."""
    cards = [dict(c) for c in data.KPIS]
    depts = gold.with_bor(gold.bed_occupancy())
    if depts:
        bor = gold.bor_toan_vien(depts)
        tong_giuong = sum(d["beds"] for d in depts)
        dang_dung = sum(d["occupied"] for d in depts)
        asof = gold.census_date()
        moc = f" · census {asof}" if asof else ""
        if bor is not None:
            cards[0] = {**cards[0], "value": bor,
                        "status": "warning" if bor > 85 else "success"}
        cards[1] = {**cards[1], "value": f"{dang_dung}/{tong_giuong}",
                    "trend": f"{tong_giuong - dang_dung} trống{moc}"}
    los = gold.los_noi_tru()
    if los is not None:
        # Thay card 'Dự báo xuất viện' (AI mock, không có nguồn) bằng LOS thật.
        cards[3] = {"label": "LOS trung bình", "value": los, "unit": "ngày",
                    "trend": "khoa nội trú · gold mart", "status": "info"}
    return cards


@router.get("/departments")
def departments(name: str | None = Query(None, description="Lọc theo tên khoa")):
    """Heatmap giường theo khoa — số giường & số đang dùng là THẬT.

    LƯU Ý: `bed_map` là dựng lại (n giường đầu = occupied, phần còn lại = free),
    KHÔNG phải sơ đồ giường thật. HIS có `bedid` nhưng gold chưa map số hiệu giường
    → không biết giường số mấy đang có người. Dùng để vẽ heatmap tỉ lệ, đừng dùng
    để tìm giường trống cụ thể.
    """
    depts = gold.with_bor(gold.bed_occupancy()) or gold.with_bor(shared.DEPTS)
    if name:
        # Khớp MỘT PHẦN: tên khoa thật là "Khoa Sản đẻ", so khớp chính xác với
        # "Sản" sẽ ra rỗng → filter vô dụng trên dữ liệu thật.
        depts = [d for d in depts if name.lower() in d["name"].lower()]
    result = []
    for d in depts:
        beds = [
            {"bed_no": i + 1,
             "state": "occupied" if i < d["occupied"] else "free"}
            for i in range(d["beds"])
        ]
        result.append({**d, "bed_map": beds})
    return result


@router.get("/inpatients")
def inpatients(
    dept: str | None = Query(None, description="Lọc theo khoa"),
    status: str | None = Query(None, description="CRITICAL / SEPSIS / OK / DISCHARGE"),
):
    """Danh sách BN nội trú — Critical & Sepsis."""
    patients = shared.INPATIENTS
    if dept:
        patients = [p for p in patients if p["dept"] == dept]
    if status:
        patients = [p for p in patients if p["status"] == status.upper()]
    return patients


@router.get("/inpatients/{mrn}")
def inpatient_detail(mrn: str):
    for p in shared.INPATIENTS:
        if p["mrn"] == mrn:
            return p
    raise HTTPException(404, f"Không tìm thấy BN {mrn}")


@router.get("/los-by-department")
def los_by_department(
    dept: str | None = Query(None, description="Lọc theo tên khoa (khớp một phần)"),
    inpatient_only: bool = Query(True, description="Chỉ khoa nội trú (so_giuong > 0)"),
    min_cases: int = Query(0, ge=0, description="Bỏ khoa có ít hơn N đợt điều trị"),
):
    """LOS trung bình theo khoa — gold mart thật.

    inpatient_only MẶC ĐỊNH true và nên để nguyên: khoa ngoại trú ('Khoa khám bệnh'
    40,459 đợt LOS 0 ngày) sẽ kéo mọi biểu đồ về 0 nếu để lẫn vào.
    """
    conds = []
    if dept:
        conds.append(f"lower(l.departmentname) LIKE lower('%{gold.safe_str(dept)}%')")
    if min_cases:
        conds.append(f"l.so_dot_dieu_tri >= {int(min_cases)}")
    if inpatient_only:
        conds.append("d.so_giuong > 0")
    where = f"WHERE {' AND '.join(conds)} " if conds else ""
    return query_or(
        f"SELECT l.departmentname, l.so_dot_dieu_tri, l.los_trung_binh "
        f"FROM {gold.GOLD}.mart_inpatient_los l "
        f"LEFT JOIN {gold.GOLD}.dim_department d ON d.departmentname = l.departmentname "
        f"{where}ORDER BY l.los_trung_binh DESC", [])
