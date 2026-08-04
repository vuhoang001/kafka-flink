#!/usr/bin/env python3
"""CẮT dữ liệu silver về ĐÚNG NGÀY HÔM NAY — xoá mọi dòng fact của ngày khác.

    python3 tools/keep_today.py --dry-run     # chỉ đếm, không xoá
    python3 tools/keep_today.py               # xoá thật

Chạy TRONG container `hdos-serving` (host .60 không có gói `trino`):
    docker exec -w /srv/hdos hdos-serving python tools/keep_today.py --dry-run

╔══════════════════════════════════════════════════════════════════════════════╗
║ ĐỌC TRƯỚC KHI CHẠY — CÁI GIÁ CỦA "CHỈ HÔM NAY"                               ║
╚══════════════════════════════════════════════════════════════════════════════╝
Bộ seed cố ý có ~90 ngày lịch sử. Cắt còn một ngày thì MẤT hẳn:

  · biểu đồ xu hướng theo ngày (lượt khám, doanh thu, TAT, PACS)
  · ALOS / số ngày nằm viện — không còn đợt nào để tính
  · doanh thu lũy kế và so sánh với hôm qua

⚠️ ĐAU NHẤT LÀ NỘI TRÚ. `fact_dieu_tri` ghi theo NGÀY NHẬP VIỆN, mà người nhập
viện tuần trước thì hôm nay VẪN ĐANG NẰM. Đo trên .60 ngày 03/08/2026: bảng này có
10 ngày dữ liệu và **0 dòng của hôm nay** — cắt theo ngày là xoá sạch, kéo theo
BN nội trú → 0, BOR → 0%, cả module M02 trống. Đây là hành vi ĐÚNG theo yêu cầu
"chỉ hôm nay", không phải lỗi; ai thấy lạ thì đọc đoạn này.

GIỮ NGUYÊN các bảng theo KỲ THÁNG/QUÝ (kế hoạch doanh thu, KPI vận hành, CME,
chấm 83 tiêu chí BYT, giám sát nhiễm khuẩn): chúng không có grain ngày, cắt theo
`current_date` là xoá nhầm cả kỳ hiện tại. Dim (danh mục) cũng giữ nguyên — xoá
danh mục thì mọi FK treo và màn hình trắng vì thiếu tên, không phải vì thiếu số.
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.shared.trino_client import query  # noqa: E402

SCHEMA = os.environ.get("HDOS_SILVER_SCHEMA", "hdos_silver.hdos_silver")

# Khoá ngày dạng số YYYYMMDD của HÔM NAY, theo timezone của session Trino.
HOM_NAY_KEY = "CAST(format_datetime(current_date, 'yyyyMMdd') AS integer)"

# bảng → điều kiện chọn dòng KHÔNG PHẢI hôm nay (tức dòng sẽ bị xoá).
#
# Mỗi bảng chọn ĐÚNG MỘT mốc thời gian định danh cho dòng đó, không phải mốc nào
# cũng được: `fact_ket_qua_xn` có 4 cột thời gian (chỉ định · lấy mẫu · chạy máy ·
# trả KQ) và lấy nhầm cột trả KQ sẽ giữ lại mẫu chỉ định hôm qua mới trả hôm nay —
# nửa nạc nửa mỡ.
XOA = {
    "fact_kham_chua_benh": "date(time_dang_ky_kham) <> current_date",
    "fact_dieu_tri": "date(time_nhap_vien_dt) <> current_date",
    "fact_giuong_thay_doi": "date(time_bat_dau_nam) <> current_date",
    "fact_thu_ngan": f"date_key <> {HOM_NAY_KEY}",
    "fact_chi_dinh_dich_vu": f"date_key <> {HOM_NAY_KEY}",
    "fact_ket_qua_xn": f"date_key_chi_dinh <> {HOM_NAY_KEY}",
    "fact_cdha": f"date_key_chi_dinh <> {HOM_NAY_KEY}",
    "fact_phau_thuat": f"ngay_key <> {HOM_NAY_KEY}",
    "fact_su_co_y_khoa": "date(time_ghi_nhan_su_co) <> current_date",
    "fact_ra_soat_ho_so_bhyt": "date(time_doi_soat) <> current_date",
    "fact_ton_kho_snapshot": f"ngay_key <> {HOM_NAY_KEY}",
    "fact_giuong_hang_ngay_snapshot": f"ngay_key <> {HOM_NAY_KEY}",
    "fact_pacs_storage": f"date_key <> {HOM_NAY_KEY}",
    "fact_ca_truc_khoa_ngay": f"ngay_key <> {HOM_NAY_KEY}",
}

# Bảng CON không có cột ngày — xác định qua cha. Phải xoá SAU cha, và điều kiện là
# "cha không còn tồn tại" chứ không phải theo ngày.
CON = {
    "fact_vat_tu_phau_thuat":
        f"ca_phau_thuat_id NOT IN (SELECT ca_phau_thuat_id FROM {SCHEMA}.fact_phau_thuat)",
}

# Ghi lại tường minh để người đọc biết KHÔNG PHẢI QUÊN — xem docstring.
GIU_NGUYEN = ["fact_ke_hoach_doanh_thu (kỳ tháng)", "fact_kpi_van_hanh (kỳ tháng)",
              "fact_cme_tich_luy (kỳ tháng)", "fact_danh_gia_tieu_chi_chat_luong (kỳ quý)",
              "fact_giam_sat_nhiem_khuan (kỳ quý)", "tất cả dim_* (danh mục)"]


def dem(bang, dieu_kien):
    r = query(f"SELECT count(*) AS n FROM {SCHEMA}.{bang} WHERE {dieu_kien}")
    return int(r[0]["n"]) if r else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    ngay = query("SELECT CAST(current_date AS varchar) AS d")[0]["d"]
    print(f"Giữ lại ĐÚNG ngày {ngay} · schema {SCHEMA}"
          f"{' · DRY-RUN' if a.dry_run else ''}\n")

    tong = 0
    for bang, dk in list(XOA.items()) + list(CON.items()):
        try:
            n = dem(bang, dk)
        except Exception as e:
            print(f"  {bang:<34} bỏ qua ({type(e).__name__})")
            continue
        con_lai = dem(bang, "true") - n
        tong += n
        nhan = "sẽ xoá" if a.dry_run else "đã xoá"
        print(f"  {bang:<34} {nhan} {n:>6} dòng · còn {con_lai:>5}")
        if not a.dry_run and n:
            query(f"DELETE FROM {SCHEMA}.{bang} WHERE {dk}")

    print(f"\n  TỔNG {'sẽ xoá' if a.dry_run else 'đã xoá'}: {tong} dòng")
    print("\n  Giữ nguyên (không có grain ngày):")
    for g in GIU_NGUYEN:
        print(f"    · {g}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
