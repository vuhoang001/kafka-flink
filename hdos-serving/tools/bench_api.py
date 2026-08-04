#!/usr/bin/env python3
"""BENCHMARK thời gian gọi API của hdos-serving.

    python3 tools/bench_api.py                       # đo trên localhost:8000
    python3 tools/bench_api.py --base http://192.168.100.60:8000
    python3 tools/bench_api.py --lan 10 --song-song 20
    python3 tools/bench_api.py --loc m01,m06         # chỉ vài nhóm endpoint

CHỈ DÙNG THƯ VIỆN CHUẨN — chạy được thẳng trên .60 (máy đó không có venv).

╔══════════════════════════════════════════════════════════════════════════════╗
║ ĐỌC SỐ CHO ĐÚNG                                                              ║
╚══════════════════════════════════════════════════════════════════════════════╝
Ba cột, ba câu hỏi khác nhau — đừng gộp làm một:

  NGUỘI  Gọi với một tham số CHƯA AI HỎI BAO GIỜ (`?_bench=<ngẫu nhiên>`), nên
         chắc chắn trượt cache và Trino phải chạy thật. Đây là chi phí THẬT của
         endpoint, và là thứ người dùng gặp mỗi lần đổi trang / đổi bộ lọc /
         đổi ngày — vì khoá cache là NGUYÊN VĂN câu SQL.
  ẤM     Gọi lại y hệt nhiều lần. Đo đường cache, KHÔNG phải đo hệ thống. Số này
         đẹp không có nghĩa là hệ thống nhanh.
  p95    Của các lần ấm. Lệch xa trung vị = có worker chưa làm nóng (cache L2
         hỏng?) hoặc máy đang bận việc khác.

⚠️ `.60` DÙNG CHUNG NHIỀU DỰ ÁN — số đo lúc rảnh và lúc bận lệch cả chục lần. Chạy
ít nhất hai lượt cách nhau vài phút trước khi kết luận.

⚠️ ĐO TỪ ĐÂU CŨNG ĐỔI KẾT QUẢ. Chạy trên chính .60 thì loại được mạng; chạy từ máy
dev thì có thêm độ trễ VPN. Cột "nguội" ít bị ảnh hưởng (nó hàng trăm ms), cột
"ấm" thì gần như toàn là mạng.
"""

import argparse
import json
import random
import statistics
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

# Endpoint có tham số bắt buộc hoặc gây tác dụng phụ — bỏ khỏi benchmark.
BO_QUA = ("/ingest", "/openapi", "/docs", "/redoc", "/health")

# Bộ endpoint của từng MÀN, để đo "nạp một trang" đúng như front-end làm.
MAN_HINH = {
    "Dashboard": ["/api/v1/dashboard/kpis", "/api/v1/dashboard/bed-occupancy",
                  "/api/v1/dashboard/care-status", "/api/v1/dashboard/patient-flow",
                  "/api/v1/dashboard/revenue-breakdown", "/api/v1/dashboard/alerts",
                  "/api/v1/dashboard/ems"],
    "Khám chữa bệnh": ["/api/v1/m01/kpis", "/api/v1/m01/flow-daily",
                       "/api/v1/m01/status-breakdown", "/api/v1/m01/visits-by-department",
                       "/api/v1/m01/clinic-rooms", "/api/v1/m01/emergency-cases",
                       "/api/v1/m01/emergency-unassigned", "/api/v1/m01/patient-flow-steps"],
    "Tài chính": ["/api/v1/m06/revenue/kpis", "/api/v1/m06/rcm/kpis",
                  "/api/v1/m06/revenue/breakdown", "/api/v1/m06/insurance-claims",
                  "/api/v1/m06/billing-alerts"],
}


def goi(url, timeout=200):
    """Trả (giây, số byte, mã lỗi hoặc None). Lỗi vẫn tính giờ — endpoint hỏng mà
    chậm cũng là thông tin, bỏ qua nó là giấu mất nửa vấn đề."""
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            n = len(r.read())
        return time.perf_counter() - t0, n, None
    except urllib.error.HTTPError as e:
        return time.perf_counter() - t0, 0, f"HTTP {e.code}"
    except Exception as e:
        return time.perf_counter() - t0, 0, type(e).__name__


def lay_endpoint(base, loc):
    """Danh sách GET không có tham số đường dẫn, đọc từ openapi.json."""
    with urllib.request.urlopen(f"{base}/openapi.json", timeout=60) as r:
        spec = json.load(r)
    eps = []
    for p, m in spec.get("paths", {}).items():
        if "get" not in m or "{" in p or any(b in p for b in BO_QUA):
            continue
        if loc and not any(k in p for k in loc):
            continue
        eps.append(p)
    return sorted(eps)


def do_mot(base, ep, lan):
    """(nguội, ấm_trung_vị, p95_ấm, byte, lỗi) của một endpoint."""
    # Tham số lạ → SQL khác → chắc chắn trượt cả L1 lẫn L2.
    noi = "&" if "?" in ep else "?"
    t_nguoi, n, loi = goi(f"{base}{ep}{noi}_bench={random.randrange(10**9)}")
    am = []
    for _ in range(lan):
        t, n2, l2 = goi(f"{base}{ep}")
        am.append(t)
        n = n or n2
        loi = loi or l2
    am.sort()
    p95 = am[min(len(am) - 1, int(len(am) * 0.95))] if am else 0.0
    return t_nguoi, statistics.median(am) if am else 0.0, p95, n, loi


def do_trang(base, ten, eps, song_song):
    """Nạp cả màn: bắn song song đúng bộ endpoint của nó, lấy wall-time."""
    def mot(e):
        return goi(f"{base}{e}")[0]

    t0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=min(song_song, len(eps))) as pool:
        list(pool.map(mot, eps))
    return time.perf_counter() - t0


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default="http://localhost:8000")
    ap.add_argument("--lan", type=int, default=6, help="số lần gọi ấm mỗi endpoint")
    ap.add_argument("--song-song", type=int, default=16, help="mức đồng thời khi đo tải")
    ap.add_argument("--loc", default="", help="lọc endpoint theo chuỗi, ngăn bởi dấu phẩy")
    a = ap.parse_args()
    loc = [s for s in a.loc.split(",") if s]

    print(f"Benchmark {a.base} · {a.lan} lần ấm/endpoint · {time.strftime('%F %T')}\n")

    eps = lay_endpoint(a.base, loc)
    print(f"{'ENDPOINT':<48}{'nguội':>9}{'ấm':>9}{'p95':>9}{'KB':>7}  lỗi")
    print("─" * 90)
    ket = []
    for ep in eps:
        nguoi, am, p95, n, loi = do_mot(a.base, ep, a.lan)
        ket.append((nguoi, am, ep))
        print(f"{ep:<48}{nguoi:>8.3f}s{am:>8.3f}s{p95:>8.3f}s{n / 1024:>7.1f}"
              f"  {loi or ''}")

    print("\n── TỔNG HỢP ─────────────────────────────────────────────")
    ng = sorted(k[0] for k in ket)
    am_ = sorted(k[1] for k in ket)
    print(f"  {len(ket)} endpoint")
    print(f"  nguội : trung vị {statistics.median(ng):.3f}s · "
          f"p90 {ng[int(len(ng) * 0.9)]:.3f}s · chậm nhất {ng[-1]:.3f}s")
    print(f"  ấm    : trung vị {statistics.median(am_):.3f}s · "
          f"p90 {am_[int(len(am_) * 0.9)]:.3f}s · chậm nhất {am_[-1]:.3f}s")

    print("\n  5 endpoint NGUỘI chậm nhất (đây là chỗ đáng sửa):")
    for nguoi, am, ep in sorted(ket, reverse=True)[:5]:
        print(f"    {nguoi:6.3f}s  (ấm {am:.3f}s)  {ep}")

    print("\n── NẠP MỘT TRANG (bắn song song như front-end) ──────────")
    for ten, man in MAN_HINH.items():
        co = [e for e in man if e in eps] or man
        t1 = do_trang(a.base, ten, co, a.song_song)
        t2 = do_trang(a.base, ten, co, a.song_song)
        print(f"  {ten:<18} {len(co)} request → lần đầu {t1 * 1000:6.0f} ms · "
              f"lần sau {t2 * 1000:6.0f} ms")
    return 0


if __name__ == "__main__":
    sys.exit(main())
