#!/usr/bin/env python3
"""NGUỒN THỨ HAI của bộ dữ liệu mock: một MySQL đóng vai HỆ NGUỒN (HIS).

Trước đây bộ mock chỉ có MỘT nguồn — `seed/*.csv`. CSV thì tiện commit và sửa
tay, nhưng nó KHÔNG giống thứ mà bên thứ ba thật sự cầm: một database có schema,
có kiểu, có khoá chính. Module này dựng đúng cái đó rồi cho `seed_reset.py` đọc
từ nó thay vì đọc CSV (`--source mysql`).

BA ĐIỀU QUYẾT ĐỊNH CÁCH ĐỌC FILE NÀY

1. NGUỒN SỰ THẬT VỀ SCHEMA VẪN LÀ `silver.TABLE_SPECS` — không có bảng kiểu thứ
   hai ở đây. Kiểu cột MySQL suy ra từ kiểu Arrow đã khai bên đó (`ARROW_TO_MYSQL`),
   danh sách cột lấy từ `seed_build.COLUMNS`, khoá chính lấy từ `key` / `key_parts`.
   Thêm một cột vào TABLE_SPECS là schema MySQL tự có cột đó ở lần sinh DDL sau;
   `kiem_dong_bo()` chạy lúc import sẽ chặn nếu hai bên lệch nhau. Đây chính là
   bài học đã ghi ở đầu `schemas.py`: có bảng kiểu thứ hai là có chỗ để lệch.

2. MYSQL GIỮ ĐÚNG TẬP CỘT CỦA CSV, KHÔNG GIỮ KHOÁ SUY DIỄN. 10 bảng có
   `key_parts` (vd `fact_ton_kho_snapshot`) mang thêm một khoá thay thế
   (`id_ton_kho`) do CHÍNH tầng ingest dựng từ các phần khoá. Hệ nguồn không biết
   tới nó, nên bảng MySQL cũng không có — thay vào đó `key_parts` làm PRIMARY KEY
   ghép. Nhét khoá suy diễn vào nguồn là mời người ta sửa tay một giá trị mà
   ingest sẽ tính đè lên.

3. ĐỌC RA TRẢ VỀ ĐÚNG DẠNG CHUỖI CỦA CSV. `read_rows()` không trả `datetime`
   hay `int` mà trả chuỗi y hệt ô CSV tương ứng ("2026-07-27T08:15:00", "true",
   "" cho NULL). Nhờ vậy toàn bộ đường ống phía sau của `seed_reset.py` — tịnh
   tiến thời gian (`shift_value`), tính lại `dim_date`, ép kiểu canonical
   (`to_canonical`) — dùng CHUNG một nhánh code cho cả hai nguồn. Nguồn nào cũng
   ra cùng một payload; không có nhánh "nếu là MySQL thì...", nên không có chỗ để
   hai nguồn trôi khỏi nhau.
   (Ngoại lệ đã biết và vô hại: cột DOUBLE ghi "12" trong CSV đọc ra thành "12.0"
   — khác mặt chữ, giống hệt sau `to_canonical`, vốn là thứ được POST đi.)

Ô TRỐNG CSV = NULL trong MySQL và ngược lại. Xem chú thích cùng tên ở
`seed_reset.py`: cột `str | None` mà nhận chuỗi rỗng thì mọi điều kiện `IS NULL`
(ca chưa phân công bác sĩ, giường đang trống) sai hết.

Dependency: `PyMySQL` (thuần Python, đã khai trong requirements.txt). Import nằm
TRONG hàm `connect()` để các tool chỉ cần sinh DDL — vd `mysql_load.py --emit-ddl`
— vẫn chạy được trên máy chưa cài driver.
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.modules.ingest.silver import TABLE_SPECS  # noqa: E402
from seed_build import COLUMNS  # noqa: E402

# Thứ tự bảng: dim trước fact, y như thứ tự nạp của seed_reset (COLUMNS đã khai đúng).
TABLES = list(COLUMNS)

# ── Kiểu Arrow (silver) → kiểu cột MySQL ─────────────────────────────────────
#
# VARCHAR(512) chứ không phải TEXT: giá trị dài nhất trong bộ seed hiện tại là 134
# ký tự (`dim_phan_nhom_ven.mo_ta_nhom_VEN`), 512 cho gấp gần 4 lần chỗ thở mà vẫn
# index được thẳng. Bảng rộng nhất (`fact_phau_thuat`, 17 cột chuỗi ngoài khoá)
# chiếm ~34KB/dòng theo cách tính của InnoDB — dưới trần 65.535 byte.
#
# Cột nằm trong KHOÁ CHÍNH thì hẹp hơn (VARCHAR(64), xem KEY_STRING): khoá ghép 4
# phần × VARCHAR(512) utf8mb4 = 8.192 byte, vượt trần 3.072 byte của index InnoDB
# và MySQL sẽ từ chối tạo bảng. Mọi khoá chuỗi trong bộ seed dài nhất 24 ký tự.
#
# DATETIME chứ không DATETIME(6): mốc thời gian trong bộ seed đều tròn giây.
ARROW_TO_MYSQL = {
    "string": "VARCHAR(512)",
    "int32": "INT",
    "int64": "BIGINT",
    "double": "DOUBLE",
    "bool": "TINYINT(1)",
    "date32[day]": "DATE",
    "timestamp[us]": "DATETIME",
}
KEY_STRING = "VARCHAR(64)"

DB_CHARSET = "utf8mb4"


def cot_nguon(table: str) -> list[str]:
    """Các cột hệ nguồn giữ = đúng header CSV. Xem điều 2 ở đầu file."""
    return COLUMNS[table]


def cot_khoa(table: str) -> tuple[str, ...]:
    """PRIMARY KEY: `key_parts` nếu có, không thì `key`."""
    spec = TABLE_SPECS[table]
    return tuple(spec.get("key_parts") or (spec["key"],))


def kieu_arrow(table: str) -> dict[str, str]:
    """{cột: tên kiểu Arrow} — chỉ các cột hệ nguồn giữ."""
    giu = set(cot_nguon(table))
    return {c: str(ty) for c, ty, _ in TABLE_SPECS[table]["cols"] if c in giu}


def kiem_dong_bo() -> None:
    """Chặn lệch giữa TABLE_SPECS và COLUMNS NGAY LÚC IMPORT.

    Không có bước này thì một cột thêm vào TABLE_SPECS mà quên thêm vào COLUMNS
    (hoặc ngược lại) sẽ đi thẳng vào DDL dưới dạng KeyError giữa lúc nạp, hoặc tệ
    hơn: bảng MySQL thiếu cột và mọi dòng nạp qua nguồn này im lặng mất giá trị đó.
    """
    for t in TABLES:
        if t not in TABLE_SPECS:
            raise RuntimeError(f"{t}: có trong seed_build.COLUMNS nhưng không có trong TABLE_SPECS")
        co_spec = {c for c, _, _ in TABLE_SPECS[t]["cols"]}
        thieu = [c for c in cot_nguon(t) if c not in co_spec]
        if thieu:
            raise RuntimeError(f"{t}: cột {thieu} có trong CSV nhưng TABLE_SPECS không khai")
        thieu_khoa = [c for c in cot_khoa(t) if c not in set(cot_nguon(t))]
        if thieu_khoa:
            raise RuntimeError(
                f"{t}: cột khoá {thieu_khoa} không nằm trong tập cột hệ nguồn — "
                "khoá ghép phải dựng được từ chính dữ liệu nguồn")
    thua = [t for t in TABLE_SPECS if t not in COLUMNS]
    if thua:
        raise RuntimeError(f"TABLE_SPECS có bảng {thua} mà bộ seed không có cột — bổ sung COLUMNS")


kiem_dong_bo()


# ── Sinh DDL ──────────────────────────────────────────────────────────────────
def ddl_bang(table: str) -> str:
    kieu = kieu_arrow(table)
    khoa = cot_khoa(table)
    dong = []
    for c in cot_nguon(table):
        my = ARROW_TO_MYSQL[kieu[c]]
        if c in khoa:
            if kieu[c] == "string":
                my = KEY_STRING
            my += " NOT NULL"
        dong.append(f"  `{c}` {my}")
    dong.append("  PRIMARY KEY (" + ", ".join(f"`{c}`" for c in khoa) + ")")
    return (f"CREATE TABLE IF NOT EXISTS `{table}` (\n"
            + ",\n".join(dong)
            + f"\n) ENGINE=InnoDB DEFAULT CHARSET={DB_CHARSET};")


def schema_sql(tables: list[str] | None = None) -> str:
    """Toàn bộ script DDL. Tất định — cùng TABLE_SPECS thì ra đúng byte cũ."""
    dau = [
        "-- SINH TỰ ĐỘNG bởi tools/mysql_load.py --emit-ddl. ĐỪNG SỬA TAY.",
        "-- Nguồn sự thật: app/modules/ingest/silver.py TABLE_SPECS + tools/seed_build.py COLUMNS.",
        "-- Sửa schema = sửa TABLE_SPECS rồi chạy lại `make mysql-ddl`.",
        f"-- {len(tables or TABLES)} bảng, dim trước fact (đúng thứ tự nạp của seed_reset.py).",
        "",
    ]
    return "\n".join(dau) + "\n\n".join(ddl_bang(t) for t in (tables or TABLES)) + "\n"


# ── Chuyển đổi giá trị: ô CSV ↔ giá trị MySQL ────────────────────────────────
def to_db(arrow_t: str, cell: str | None):
    """Ô CSV (chuỗi) → giá trị cho pymysql. "" → NULL (xem đầu file)."""
    if cell is None or cell == "":
        return None
    if arrow_t == "bool":
        # Nhận cả "true"/"1"/"t"/"yes" cho khớp `_bool` của silver.py — CSV do người
        # sửa tay không phải lúc nào cũng viết đúng một dạng.
        return 1 if str(cell).strip().lower() in ("true", "1", "t", "yes") else 0
    if arrow_t in ("int32", "int64"):
        return int(cell)
    if arrow_t == "double":
        return float(cell)
    if arrow_t == "date32[day]":
        return str(cell)[:10]
    if arrow_t == "timestamp[us]":
        return str(cell).replace("T", " ")
    return str(cell)


def from_db(arrow_t: str, v) -> str:
    """Giá trị MySQL → ô CSV tương đương. NULL → "" (xem điều 3 ở đầu file)."""
    if v is None:
        return ""
    if arrow_t == "bool":
        return "true" if v else "false"
    if arrow_t == "timestamp[us]":
        return v.strftime("%Y-%m-%dT%H:%M:%S")
    if arrow_t == "date32[day]":
        return v.isoformat()
    if arrow_t == "double":
        return repr(float(v))
    return str(v)


# ── Kết nối ───────────────────────────────────────────────────────────────────
def cau_hinh() -> dict:
    """Tham số kết nối từ env.

    Mặc định là GÓC NHÌN TỪ HOST (127.0.0.1:3307) chứ không phải từ trong mạng
    docker: chạy tay để soi dữ liệu là việc hay xảy ra nhất. Container
    `hdos-serving` được compose đặt sẵn `MYSQL_SOURCE_HOST=hdos-mysql` +
    `MYSQL_SOURCE_PORT=3306` nên `make mysql-load` vẫn trỏ đúng.
    """
    return {
        "host": os.environ.get("MYSQL_SOURCE_HOST", "127.0.0.1"),
        "port": int(os.environ.get("MYSQL_SOURCE_PORT", "3307")),
        "user": os.environ.get("MYSQL_SOURCE_USER", "hdos"),
        "password": os.environ.get("MYSQL_SOURCE_PASSWORD", "hdos"),
        "database": os.environ.get("MYSQL_SOURCE_DB", "hdos_source"),
    }


def connect(**doi):
    try:
        import pymysql
    except ModuleNotFoundError as e:
        raise SystemExit(
            "Thiếu driver MySQL. Cài bằng: pip install PyMySQL\n"
            "(đã khai trong hdos-serving/requirements.txt — image serving có sẵn)") from e
    cfg = cau_hinh() | doi
    mo_ta = f"{cfg['user']}@{cfg['host']}:{cfg['port']}/{cfg.get('database') or '-'}"
    try:
        return pymysql.connect(charset=DB_CHARSET, autocommit=False,
                               # Chuỗi rỗng vs NULL là chuyện sống còn ở đây, nên
                               # đừng để MySQL âm thầm cắt bớt / ép kiểu: bật strict
                               # ngay ở phiên, không phụ thuộc cấu hình server.
                               sql_mode="STRICT_ALL_TABLES", **cfg)
    except Exception as e:
        raise SystemExit(f"Không kết nối được MySQL nguồn ({mo_ta}): {e}\n"
                         "  Đã `make mysql-up` chưa? Xem hdos-serving/mysql/README.md") from e


# ── Đọc / ghi ─────────────────────────────────────────────────────────────────
def read_rows(conn, table: str) -> list[dict[str, str]]:
    """Một bảng MySQL → list ô CSV tương đương, sắp theo khoá chính.

    Sắp theo khoá để hai lần đọc luôn ra cùng thứ tự (MySQL không hứa thứ tự khi
    thiếu ORDER BY). Thứ tự không đổi ý nghĩa — ingest khử trùng theo khoá tự
    nhiên, mà bộ seed không có khoá trùng — nhưng nó làm việc đối chiếu hai nguồn
    trở nên so sánh được.
    """
    cols = cot_nguon(table)
    kieu = kieu_arrow(table)
    sql = ("SELECT " + ", ".join(f"`{c}`" for c in cols)
           + f" FROM `{table}` ORDER BY " + ", ".join(f"`{c}`" for c in cot_khoa(table)))
    cur = conn.cursor()
    cur.execute(sql)
    return [{c: from_db(kieu[c], v) for c, v in zip(cols, hang)} for hang in cur.fetchall()]


def write_rows(conn, table: str, rows: list[dict[str, str]]) -> int:
    """Ghi đè một bảng bằng các ô CSV. REPLACE để chạy lại được nhiều lần."""
    cols = cot_nguon(table)
    kieu = kieu_arrow(table)
    sql = (f"REPLACE INTO `{table}` (" + ", ".join(f"`{c}`" for c in cols)
           + ") VALUES (" + ", ".join(["%s"] * len(cols)) + ")")
    du_lieu = [tuple(to_db(kieu[c], r.get(c, "")) for c in cols) for r in rows]
    if not du_lieu:
        return 0
    cur = conn.cursor()
    # Chia lô: một câu INSERT khổng lồ dễ đụng max_allowed_packet (mặc định 64MB
    # của MySQL 8 thì thừa cho bộ seed, nhưng nguồn này vốn để người ta đổ dữ liệu
    # lớn hơn vào).
    for i in range(0, len(du_lieu), 1000):
        cur.executemany(sql, du_lieu[i:i + 1000])
    return len(du_lieu)
