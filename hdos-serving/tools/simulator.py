#!/usr/bin/env python3
"""Simulator "chương trình đang chạy" — sinh lượt khám giả rồi ingest vào
`fact_kham_chua_benh` qua ĐÚNG API ingest, để dashboard M01 trông như đang chạy thật.

Mô phỏng DÒNG CHẢY thật: bệnh nhân đăng ký (Đang chờ) → được gọi vào (Đang khám)
→ khám xong (Đã khám). Mỗi tick hoặc tạo lượt mới, hoặc đẩy một lượt đang xử lý
tiến 1 bước (re-POST cùng so_kham_benh_id — ingest upsert theo PK nên cập nhật,
không nhân đôi). Nhờ vậy "Chờ khám TB" / "Chờ tối đa" biến động như hàng đợi thật.

╔══════════════════════════════════════════════════════════════════════════════╗
║ HƯỚNG DẪN CHẠY (đọc lại lúc nào cũng được)                                    ║
╚══════════════════════════════════════════════════════════════════════════════╝

Có HAI công cụ mock, dùng cho hai mục đích khác nhau — thường chạy nối tiếp:

  1) make seed-reset     → nạp BỘ NỀN CỐ ĐỊNH cho cả 33 bảng (chạy 1 lần).
  2) tools/simulator.py  → giả "đang chạy" REALTIME cho HÔM NAY (vòng lặp).

Điều kiện trước khi chạy:
  • Serving API (hdos-serving) đang chạy — mặc định cổng 8000. Đổi địa chỉ qua
    env SIM_API_BASE.
  • Dùng Python trong venv của project: dùng `.venv/bin/python` (đừng dùng
    `python` hệ thống — thiếu package `app.shared`, `trino`...).
  • Nếu server bật INGEST_API_KEY thì phải truyền key (xem bên dưới).

──────────────────────────────────────────────────────────────────────────────
BƯỚC 1 — Đổ nền bằng bộ seed cố định (chạy 1 lần)
──────────────────────────────────────────────────────────────────────────────
    make seed-reset-dry     # xem trước sẽ xoá/nạp gì
    make seed-reset         # XOÁ SẠCH raw + silver (33 bảng) rồi nạp lại

Nạp cả 24 dim + 9 fact của M01→M04 từ `seed/*.csv`, mốc thời gian tự dịch để
ngày neo = hôm nay. Bộ này CỐ ĐỊNH nên hai lần chạy ra cùng kết quả.

(Trước đây bước này là `tools/mockdata.py` + vài script seed rời. Chúng đã bị gỡ
bỏ: mỗi cái sinh một bộ khác nhau nên chạy lẫn là khoá ngoại không khớp giữa các
module, và không lần nào tái hiện lại được y hệt.)

──────────────────────────────────────────────────────────────────────────────
BƯỚC 2 — Giả "đang chạy" realtime cho HÔM NAY bằng simulator.py (file này)
──────────────────────────────────────────────────────────────────────────────
    cd kafka-flink/hdos-serving

    .venv/bin/python tools/simulator.py            # vòng lặp ~30s/tick, Ctrl+C để dừng
    .venv/bin/python tools/simulator.py --once     # chạy đúng 1 tick rồi thoát (test)
    .venv/bin/python tools/simulator.py --cleanup  # xoá sạch dữ liệu do simulator tạo

    # Đổi cấu hình bằng biến môi trường (xem phần HẰNG SỐ bên dưới), ví dụ:
    SIM_API_BASE=http://192.168.100.60:8000 SIM_INTERVAL_SECONDS=10 \
    SIM_EMERGENCY_PROB=0.15 .venv/bin/python tools/simulator.py

Mọi bản ghi của simulator được đánh dấu để dọn dễ: source="simulator",
so_kham_benh_id prefix "SIM-", ma_benh_nhan prefix "SIMBN". `--cleanup` xoá đúng
các prefix này (không đụng dữ liệu của bộ seed).

⚠️ `make seed-reset` XOÁ SẠCH 33 bảng nên nó cuốn theo cả dữ liệu simulator đang
có. Thứ tự đúng là seed-reset TRƯỚC, rồi mới bật simulator.

──────────────────────────────────────────────────────────────────────────────
BƯỚC 2 — Giả "đang chạy" realtime cho HÔM NAY bằng simulator.py (file này)
──────────────────────────────────────────────────────────────────────────────
    cd kafka-flink/hdos-serving

    .venv/bin/python tools/simulator.py            # vòng lặp ~30s/tick, Ctrl+C để dừng
    .venv/bin/python tools/simulator.py --once     # chạy đúng 1 tick rồi thoát (test)
    .venv/bin/python tools/simulator.py --cleanup  # xoá sạch dữ liệu do simulator tạo

    # Đổi cấu hình bằng biến môi trường (xem phần HẰNG SỐ bên dưới), ví dụ:
    SIM_API_BASE=http://192.168.100.60:8000 SIM_INTERVAL_SECONDS=10 \
    SIM_EMERGENCY_PROB=0.15 .venv/bin/python tools/simulator.py

Mọi bản ghi của simulator được đánh dấu để dọn dễ: source="simulator",
so_kham_benh_id prefix "SIM-", ma_benh_nhan prefix "SIMBN". `--cleanup` xoá đúng
các prefix này (không đụng dữ liệu của bộ seed, prefix "SK26"/"BN26").

──────────────────────────────────────────────────────────────────────────────
KIỂM CHỨNG trên front-end
──────────────────────────────────────────────────────────────────────────────
Cả hai công cụ ghi vào iceberg.hdos_silver → trang M01 (/clinical) sống ngay.
Card "Tổng số ca cấp cứu trong ngày" + drawer khi bấm mũi tên đọc ca cấp cứu
của current_date; cả bộ seed lẫn simulator đều sinh ca cấp cứu cho hôm nay nên
bảng có dữ liệu. Muốn NHIỀU ca cấp cứu hơn để dễ thấy: tăng SIM_EMERGENCY_PROB
(vd 0.15 = 15%).

NGUỒN DỮ LIỆU: ingest ghi vào iceberg.hdos_silver. Các KPI card (Tổng lượt khám,
Chờ khám TB, Chờ tối đa, Tổng số BN) đọc iceberg → SỐNG ĐỘNG NGAY. Muốn các drawer
(Chờ khám / Chờ tối đa) cũng sống động thì cấu hình hdos-serving:
    HDOS_SILVER_DM_SCHEMA=iceberg.hdos_silver
    HDOS_SILVER_DM_TIME_VARCHAR=0

Cấu hình qua biến môi trường (xem phần HẰNG SỐ). Chỉ dùng thư viện chuẩn cho vòng
lặp (urllib) — riêng --cleanup cần gói `trino`.
"""

import json
import os
import random
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta

# ── Cấu hình (env, có mặc định hợp lý) ────────────────────────────────────────
API_BASE = os.environ.get("SIM_API_BASE", "http://localhost:8000").rstrip("/")
INTERVAL = float(os.environ.get("SIM_INTERVAL_SECONDS", "30"))
NEW_VISIT_PROB = float(os.environ.get("SIM_NEW_VISIT_PROB", "0.6"))   # còn lại: đẩy lượt cũ
NEW_PATIENT_PROB = float(os.environ.get("SIM_NEW_PATIENT_PROB", "0.2"))  # còn lại: dùng pool
EMERGENCY_PROB = float(os.environ.get("SIM_EMERGENCY_PROB", "0.08"))
SEED_PATIENTS = int(os.environ.get("SIM_SEED_PATIENTS", "6"))
MAX_BACKDATE_MIN = int(os.environ.get("SIM_MAX_BACKDATE_MIN", "20"))  # lùi giờ ĐK để có chờ thật
API_KEY = os.environ.get("INGEST_API_KEY")  # nếu server bật INGEST_API_KEY

# Mã phòng ban khớp iceberg.hdos_silver.dim_phong_ban (PB001..PB025) để join ra tên khoa.
DEPTS = [f"PB{n:03d}" for n in range(1, 26)]

_HO = ["Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Vũ", "Đặng", "Bùi", "Đỗ", "Hồ", "Ngô", "Dương", "Lý"]
_DEM = ["Văn", "Thị", "Hữu", "Đức", "Minh", "Quang", "Thanh", "Ngọc", "Gia", "Bá", "Kim", "Diệu"]
_TEN = ["An", "Bình", "Cường", "Dũng", "Hà", "Hoa", "Hùng", "Khánh", "Linh", "Mai",
        "Nam", "Phượng", "Quân", "Sơn", "Trang", "Vinh", "Yến"]

# ── Trạng thái trong bộ nhớ ───────────────────────────────────────────────────
_pool: list[dict] = []    # bệnh nhân đã ingest: [{"ma","ten"}]
_active: list[dict] = []  # lượt đang xử lý (Đang chờ/Đang khám), giữ nguyên dict để re-POST
_counter = 0


def _next() -> int:
    global _counter
    _counter += 1
    return _counter


def _now_iso(offset_min: int = 0) -> str:
    return (datetime.now() - timedelta(minutes=offset_min)).strftime("%Y-%m-%dT%H:%M:%S")


def _rand_name() -> str:
    return f"{random.choice(_HO)} {random.choice(_DEM)} {random.choice(_TEN)}"


def _post(table: str, rows: list[dict]) -> dict | None:
    body = json.dumps({"rows": rows, "source": "simulator"}).encode()
    headers = {"Content-Type": "application/json"}
    if API_KEY:
        headers["X-API-Key"] = API_KEY
    req = urllib.request.Request(
        f"{API_BASE}/api/v1/ingest/{table}", data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        print(f"  [!] {table} HTTP {e.code}: {e.read()[:300]}")
    except Exception as e:  # noqa: BLE001 — tool demo, log rồi bỏ qua tick này
        print(f"  [!] {table} lỗi: {e}")
    return None


def _empty_fact() -> dict:
    """Mọi trường nullable phải có MẶT KEY (pydantic `X | None` = key bắt buộc, value nullable)."""
    return {k: None for k in (
        "ma_nhan_vien", "trang_thai_xn_id", "ma_tt_thanh_toan", "trang_thai_ylenh_thuoc",
        "time_bat_dau_kham", "time_chi_dinh_cls", "time_lay_mau", "time_chay_may_xn",
        "time_tra_ket_qua_xn", "time_ra_ylenh", "time_thanh_toan", "time_xuat_thuoc",
        "time_hoan_thanh",
    )}


def _add_patient() -> dict:
    p = {"ma": f"SIMBN{_next():05d}", "ten": f"{_rand_name()} (sim)"}
    if _post("dim_benh_nhan", [{"ma_benh_nhan": p["ma"], "ten_benh_nhan": p["ten"]}]):
        _pool.append(p)
        print(f"  + Bệnh nhân {p['ma']} · {p['ten']}")
    return p


def _register() -> None:
    """Tạo một lượt khám MỚI ở trạng thái Đang chờ (đã lùi giờ ĐK để có số phút chờ thật)."""
    p = _add_patient() if (not _pool or random.random() < NEW_PATIENT_PROB) else random.choice(_pool)
    v = _empty_fact()
    v.update({
        "so_kham_benh_id": f"SIM-{datetime.now():%Y%m%d%H%M%S}-{_next()}",
        "benh_nhan_ma": p["ma"],
        "benh_nhan_ten": p["ten"],
        "ma_phong_ban": random.choice(DEPTS),
        "trang_thai_kham_id": 1,
        "is_ca_cap_cuu": random.random() < EMERGENCY_PROB,
        "is_phan_cong_KCB": True,
        "trang_thai_nhap_vien": False,   # mới đăng ký, chưa khám xong → chưa quyết
        "time_dang_ky_kham": _now_iso(random.randint(1, MAX_BACKDATE_MIN)),
    })
    if _post("fact_kham_chua_benh", [v]):
        _active.append(v)
        cc = " · CẤP CỨU" if v["is_ca_cap_cuu"] else ""
        print(f"  → Đăng ký khám {v['so_kham_benh_id']} · {p['ten']} · {v['ma_phong_ban']} · Đang chờ{cc}")


def _advance() -> None:
    """Đẩy một lượt đang xử lý tiến 1 bước: Đang chờ→Đang khám hoặc Đang khám→Đã khám."""
    v = random.choice(_active)
    if v["trang_thai_kham_id"] == 1:
        v["trang_thai_kham_id"] = 2
        v["time_bat_dau_kham"] = _now_iso()
        label = "Đang khám (đã vào khám)"
    else:
        v["trang_thai_kham_id"] = 3
        v["time_hoan_thanh"] = _now_iso()
        # Khám xong mới chốt được có nhập viện hay không; ca cấp cứu vào nhiều hơn.
        v["trang_thai_nhap_vien"] = random.random() < (0.35 if v["is_ca_cap_cuu"] else 0.06)
        _active.remove(v)
        label = "Đã khám (xong, rời hàng đợi)"
    if _post("fact_kham_chua_benh", [v]):
        print(f"  ↻ {v['so_kham_benh_id']} · {v['benh_nhan_ten']} → {label}")


def _tick() -> None:
    if not _active or random.random() < NEW_VISIT_PROB:
        _register()
    else:
        _advance()


def _cleanup() -> None:
    try:
        import trino
    except ImportError:
        print("Thiếu gói `trino`. Chạy tay 2 lệnh sau trên Trino:")
        print("  DELETE FROM iceberg.hdos_silver.fact_kham_chua_benh WHERE so_kham_benh_id LIKE 'SIM-%';")
        print("  DELETE FROM iceberg.hdos_silver.dim_benh_nhan WHERE ma_benh_nhan LIKE 'SIMBN%';")
        return
    cur = trino.dbapi.connect(
        host=os.environ.get("SIM_TRINO_HOST", "localhost"),
        port=int(os.environ.get("SIM_TRINO_PORT", "8080")),
        user=os.environ.get("SIM_TRINO_USER", "hdos"),
    ).cursor()
    for tbl, cond in (
        ("iceberg.hdos_silver.fact_kham_chua_benh", "so_kham_benh_id LIKE 'SIM-%'"),
        ("iceberg.hdos_silver.dim_benh_nhan", "ma_benh_nhan LIKE 'SIMBN%'"),
    ):
        cur.execute(f"DELETE FROM {tbl} WHERE {cond}")
        cur.fetchall()
        print(f"  đã xoá dữ liệu SIM khỏi {tbl}")


def main() -> None:
    if "--cleanup" in sys.argv:
        _cleanup()
        return

    print(f"[simulator] API={API_BASE} · interval={INTERVAL}s · seed={SEED_PATIENTS} BN — Ctrl+C để dừng")
    for _ in range(SEED_PATIENTS):
        _add_patient()

    once = "--once" in sys.argv
    try:
        while True:
            print(f"[{datetime.now():%H:%M:%S}] tick — đang xử lý={len(_active)}, pool={len(_pool)} BN")
            _tick()
            if once:
                break
            time.sleep(INTERVAL)
    except KeyboardInterrupt:
        print("\n[simulator] đã dừng. Dọn dữ liệu: python tools/simulator.py --cleanup")


if __name__ == "__main__":
    main()
