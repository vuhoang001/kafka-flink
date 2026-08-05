"""Truy vấn gold dùng chung cho nhiều module (dashboard, M01, M02).

Gom vào đây để 3 router không lặp SQL — sửa 1 chỗ, cả 3 hưởng.

⚠️ KHÔNG PHẢI "REALTIME": dữ liệu HIS dừng ở ~2026-06. Mọi con số nội trú ở đây là
**census của ngày dữ liệu đầy đủ gần nhất**, không phải thời điểm thật. Luôn gắn mốc
ngày (census_date) vào trend, đừng bao giờ ghi "hôm nay".

BA CÁI BẪY ĐÃ VẤP KHI DỰNG FILE NÀY (2026-07-13) — đừng lặp lại:

1. `ngayra IS NULL` KHÔNG phải "đang nằm viện". 81/58810 dòng có ngayra NULL và
   **ngayvao cũng NULL** → đó là bản ghi rác, không phải bệnh nhân. Dùng nó ra
   BOR 10%, sai hoàn toàn. Phải dùng census: có mặt tại thời điểm D.

2. `fact_bed_stay` là 1 dòng / 1 LẦN NẰM GIƯỜNG, không phải 1 dòng / bệnh nhân —
   trung bình **5.2 dòng mỗi bệnh nhân** (chuyển giường, chuyển khoa). Đếm count(*)
   ra BOR 125-146% (vượt công suất). Phải count(DISTINCT patientrecordid).

3. Ngày MỚI NHẤT bị cắt giữa chừng (census tụt còn 50% so với 70-80% các ngày
   trước) → lấy ngày đầy đủ gần nhất = max(date_key) loại trừ chính nó.
"""

import os
import re

from fastapi import HTTPException

from app.shared.trino_client import dmy, query_or

# Catalog gold — mặc định trỏ Polaris của partner (192.168.100.66), namespace hdos_dw.
# Đổi 2 biến env này là quay về catalog local (iceberg.hdos_gold) mà không sửa code.
GOLD = "{}.{}".format(
    os.environ.get("TRINO_CATALOG", "polaris"),
    os.environ.get("HDOS_GOLD_SCHEMA", "hdos_dw"),
)

# Namespace thứ hai trên CÙNG catalog Polaris: các mart dựng từ luồng ingest của
# ta (fact_kham_chua_benh + 6 dim) — kpis, visits_by_department, emergency_cases,
# clinic_rooms, flow_daily. Tên bảng đặt trùng luôn tên endpoint của M01.
#
# Tách khỏi GOLD vì hai nguồn khác hẳn nhau: `hdos_dw` là warehouse HIS của
# partner (fact_patient_visit, mart_*), còn `hdos_dm` là data mart của luồng này.
# Đừng join hai bên: khoá bệnh nhân không khớp (patientid số vs ma_benh_nhan
# 'BN26xxxxxx' — đã thử, 0 dòng trùng).
DM = "{}.{}".format(
    os.environ.get("TRINO_CATALOG", "polaris"),
    os.environ.get("HDOS_DM_SCHEMA", "hdos_dm"),
)


# ── Chống SQL injection ──────────────────────────────────────────────────────
# trino_client.query() nhận SQL THÔ (driver không hỗ trợ bind param qua helper này),
# nên MỌI giá trị từ query string phải đi qua 2 hàm dưới. Đừng bao giờ f-string
# thẳng input của user vào SQL.

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_MONTH_RE = re.compile(r"^\d{4}-\d{2}$")


def safe_date(v, field):
    """Chỉ cho phép YYYY-MM-DD. Sai định dạng → 400, không đẩy xuống SQL."""
    if v is None:
        return None
    if not _DATE_RE.match(v):
        raise HTTPException(400, f"{field} phải dạng YYYY-MM-DD (nhận: {v!r})")
    return v


def safe_month(v, field):
    """Chỉ cho phép YYYY-MM. Sai định dạng → 400, không đẩy xuống SQL.

    Tách khỏi `safe_date` chứ không nới regex của nó: vài chỗ ghép chuỗi vào
    `DATE '…'` (bắt buộc đủ ngày) còn vài chỗ so với `format_datetime(…, 'yyyy-MM')`
    (bắt buộc KHÔNG có ngày). Một hàm nhận cả hai dạng thì mỗi chỗ gọi phải tự
    kiểm lại, và chỗ nào quên thì Trino hỏng cả câu chứ không phải lọc trượt.
    """
    if v is None:
        return None
    if not _MONTH_RE.match(v):
        raise HTTPException(400, f"{field} phải dạng YYYY-MM (nhận: {v!r})")
    return v


def safe_str(v):
    """Escape nháy đơn cho string literal trong SQL ('  →  '')."""
    return None if v is None else str(v).replace("'", "''")


def safe_limit(v, default=30, maximum=500):
    """Kẹp limit: chặn client kéo cả bảng về."""
    try:
        n = int(v)
    except (TypeError, ValueError):
        return default
    return max(1, min(n, maximum))


# ── Cột có thật hay không ────────────────────────────────────────────────────
# Cache CHỈ KẾT QUẢ DƯƠNG, khác `_CO_BANG` của dashboard (cache cả âm lẫn dương).
# Lý do: cột mới chỉ xuất hiện khi luồng ingest ghi lần đầu (`update_schema().
# union_by_name()`), tức GIỮA VÒNG ĐỜI của tiến trình serving. Cache kết quả âm
# vĩnh viễn thì cột đã có mà API vẫn trả '—' cho tới lần deploy sau. Câu hỏi
# `information_schema` rẻ và chỉ chạy lại chừng nào cột còn thiếu.
_CO_COT: dict[tuple[str, str, str], bool] = {}


def co_cot(db, source, table: str, column: str) -> bool:
    """Bảng `table` của `source` có cột `column` không.

    DÙNG TRƯỚC KHI NHẮC TÊN MỘT CỘT KHÔNG CHẮC CHẮN CÓ. `coalesce(f.cot, 0)`
    KHÔNG cứu được: Trino báo lỗi phân giải tên trước khi chạy hàm, cả câu hỏng,
    `query_or` nuốt lỗi rồi endpoint lặng lẽ rơi về nguồn dự phòng. Đúng chuyện đã
    xảy ra 03/08/2026 với `bh_tu_tra`: drawer doanh thu bỏ số thật của hôm nay để
    hiện mart tháng 6, không có lỗi nào hiện ra.
    """
    key = (source.schema, table, column)
    if _CO_COT.get(key):
        return True
    cat, _, sch = source.schema.partition(".")
    rows = db.query_or(
        f"SELECT 1 FROM {cat}.information_schema.columns "
        f"WHERE table_schema = '{sch}' AND table_name = '{table}' "
        f"  AND column_name = '{column}' LIMIT 1", None)
    _CO_COT[key] = bool(rows)
    return _CO_COT[key]

# Khoa nội trú = có so_giuong > 0 (13/37 khoa). Khoa ngoại trú phải loại: riêng
# "Khoa khám bệnh" có 40,459 đợt LOS 0 ngày, để lẫn vào là mọi trung bình toàn
# viện thành vô nghĩa (LOS toàn viện tụt từ 3.6 xuống 1.0 ngày).
_WARD = "d.so_giuong > 0"

# Ngày đầy đủ gần nhất — xem bẫy #3.
_CENSUS_DATE = (
    f"SELECT max(date_key) AS d FROM {GOLD}.fact_bed_stay "
    f"WHERE date_key < (SELECT max(date_key) FROM {GOLD}.fact_bed_stay)"
)

# Bệnh nhân CÓ MẶT tại ngày census: vào trước hết ngày, chưa ra trước đầu ngày.
_PRESENT = (
    "b.ngayvao < CAST(cd.d AS timestamp) + INTERVAL '1' DAY "
    "AND (b.ngayra IS NULL OR b.ngayra >= CAST(cd.d AS timestamp))"
)


def census_date():
    """Ngày census (dd/mm). None nếu chưa đọc được."""
    r = query_or(_CENSUS_DATE, None)
    return dmy(r[0]["d"]) if r and r[0]["d"] else None


def _dept_type(name):
    """Tên khoa → nhóm màu frontend đang dùng (giữ nguyên bảng màu cũ)."""
    n = (name or "").lower()
    if "hồi sức" in n or "cấp cứu" in n or "gây mê" in n:
        return "critical"
    if "sản" in n or "phụ" in n or "sinh sản" in n:
        return "ob"
    if "sơ sinh" in n or "nhi" in n:
        return "peds"
    if "ngoại" in n:
        return "surg"
    return "med"


def bed_occupancy():
    """Công suất giường theo khoa tại ngày census — số thật.

    beds     = dim_department.so_giuong
    occupied = số BỆNH NHÂN (distinct) có mặt tại khoa đó ngày census
    """
    return query_or(
        f"WITH cd AS ({_CENSUS_DATE}) "
        f"SELECT d.departmentname AS name, "
        f"       CAST(d.so_giuong AS integer) AS beds, "
        f"       CAST(count(DISTINCT b.patientrecordid) AS integer) AS occupied "
        f"FROM {GOLD}.dim_department d "
        f"CROSS JOIN cd "
        f"LEFT JOIN {GOLD}.fact_bed_stay b "
        f"       ON b.departmentid = d.departmentid AND {_PRESENT} "
        f"WHERE {_WARD} "
        f"GROUP BY d.departmentname, d.so_giuong "
        f"ORDER BY count(DISTINCT b.patientrecordid) DESC", [])


def with_bor(depts):
    """Gắn bor_pct + type. Chặn chia 0, kẹp trần 100% (khoa kê giường tạm thì
    occupied > beds là có thật — để nguyên sẽ ra BOR 130% trông như bug)."""
    out = []
    for d in depts:
        beds = d.get("beds") or 0
        occ = d.get("occupied") or 0
        bor = min(round(occ / beds * 100), 100) if beds else 0
        out.append({**d, "type": d.get("type") or _dept_type(d.get("name")),
                    "bor_pct": bor})
    return out


def bor_toan_vien(depts):
    """BOR toàn viện = tổng BN nội trú / tổng giường (chỉ khoa nội trú)."""
    beds = sum(d.get("beds") or 0 for d in depts)
    occ = sum(d.get("occupied") or 0 for d in depts)
    return round(occ / beds * 100) if beds else None


def los_noi_tru():
    """LOS trung bình — CHỈ khoa nội trú (xem lý do ở _WARD)."""
    r = query_or(
        f"SELECT round(sum(l.so_dot_dieu_tri * l.los_trung_binh) "
        f"           / nullif(sum(l.so_dot_dieu_tri), 0), 1) AS los "
        f"FROM {GOLD}.mart_inpatient_los l "
        f"JOIN {GOLD}.dim_department d ON d.departmentname = l.departmentname "
        f"WHERE {_WARD}", None)
    return r[0]["los"] if r else None
