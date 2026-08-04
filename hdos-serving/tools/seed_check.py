#!/usr/bin/env python3
"""KIỂM BẤT BIẾN của bộ seed — chạy TRƯỚC KHI NẠP.

    python tools/seed_check.py                 # kiểm seed/
    python tools/seed_check.py --seed-dir /tmp/x

Bộ seed liên thông chỉ có giá trị nếu **chứng minh được** là liên thông. Sinh
xong mà không kiểm thì "dữ liệu chuẩn" là lời hứa, không phải sự thật — và đúng
cái đó đã xảy ra với bộ seed trước: 1.695 lượt khám trên 50 bệnh nhân khiến mọi
tập giao nhau đều 50/50, trông như liên thông hoàn hảo, trong khi thật ra chỉ là
BÃO HOÀ (34 lượt khám và 33 ca mổ mỗi người) và ca mổ bốc bệnh nhân ngẫu nhiên
chứ không gắn với đợt nội trú nào.

Năm nhóm kiểm, mỗi nhóm chặn một loại lỗi khác nhau:

  A. TOÀN VẸN THAM CHIẾU — mọi khoá ngoại trỏ tới một dòng dim có thật.
     Chặn: join ra rỗng, LEFT JOIN ra cột NULL trên giao diện.

  B. LIÊN THÔNG — bệnh nhân có mặt ở màn hình sau thì PHẢI có bước trước.
     Chặn: bốn màn hình bốn tập bệnh nhân rời nhau (lỗi của bộ seed cũ).

  C. ĐỘ PHỦ TRẠNG THÁI — mỗi trạng thái nghiệp vụ có ÍT NHẤT một bản ghi.
     Chặn: widget luôn rỗng mà không biết là "đúng là không có" hay "SQL hỏng".

  D. NHẤT QUÁN NỘI TẠI — trạng thái khớp mốc thời gian, tồn kho khớp tiêu hao.
     Chặn: bản ghi tự mâu thuẫn (khai đã trả kết quả mà mọi mốc XN đều NULL).

  E. HỢP LÝ NGHIỆP VỤ — khoa khớp tuổi/giới, dịch vụ mổ khớp chuyên khoa, không ai
     ở hai chỗ cùng lúc. Chặn: dữ liệu KHÔNG mâu thuẫn nhưng KHÔNG XẢY RA ĐƯỢC
     ngoài đời — bé 4 tuổi nằm Nội tổng hợp, "mổ lấy thai" cho bệnh nhân nam, kíp
     mổ 7 vai trò mà chỉ 4 người. Bốn nhóm trên đều báo xanh với những dòng đó.

PASS = in "TẤT CẢ BẤT BIẾN ĐỀU ĐẠT" và thoát 0.

⚠️ FILE NÀY CHỈ KIỂM BỘ SEED, TRÊN CSV, TRƯỚC KHI NẠP. Dữ liệu do `simulator.py`
bơm thêm KHÔNG đi qua đây — nó chỉ tồn tại sau khi đã vào kho, nên có bộ kiểm
riêng cùng tinh thần:

    python tools/sim_check.py        # bất biến LIÊN THÔNG của dữ liệu simulator

Hai bộ chặn hai loại lỗi khác nhau và không thay thế nhau: file này chặn bộ nền
sinh sai, `sim_check.py` chặn các module nói ngược nhau sau khi bơm.
"""

import argparse
import csv
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

# Ngày neo lấy TỪ CHÍNH bộ sinh, không chép lại thành hằng số thứ hai ở đây: hai
# bản sao của cùng một mốc thì sớm muộn lệch nhau, và lúc đó bộ kiểm sẽ báo sai về
# đúng thứ nó sinh ra để canh. (Chạy `python tools/seed_check.py` thì thư mục
# tools/ đã nằm trong sys.path nên import thẳng được.)
from seed_build import (  # noqa: E402
    ANCHOR,
    ANCHOR_NOW,
    DT_BH_TU,
    DT_DICH_VU,
    DT_VIEN_PHI,
    HE_SO_GIA,
)

# Thêm gốc `hdos-serving/` vào path để import được `app.modules.ingest.schemas` —
# hợp đồng mà loader dùng để ép kiểu từng dòng (xem phép kiểm cuối `main()`). Cùng
# cách `seed_reset.py` làm. Chỉ cần pydantic, KHÔNG kéo theo pyarrow.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

ANCHOR_ISO = ANCHOR.isoformat()

LOI: list[str] = []
DAT = 0


def kiem(dieu_kien: bool, mo_ta: str) -> None:
    global DAT
    if dieu_kien:
        DAT += 1
    else:
        LOI.append(mo_ta)


def _rd(d: Path, t: str) -> list[dict]:
    with (d / f"{t}.csv").open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed-dir", default=str(Path(__file__).resolve().parents[1] / "seed"))
    args = ap.parse_args()
    D = Path(args.seed_dir)

    T = {t: _rd(D, t) for t in (
        "dim_benh_nhan", "dim_nhan_vien", "dim_phong_ban", "dim_giuong_benh", "dim_date",
        "dim_xet_nghiem", "dim_nhom_xn", "dim_trang_thai_cls", "dim_dich_vu_cdha",
        "dim_phong_mo", "dim_dich_vu", "dim_vat_tu", "dim_dvt", "dim_kho",
        "dim_phan_nhom_abc", "dim_phan_nhom_ven", "dim_thuoc_vtyt",
        "fact_kham_chua_benh", "fact_dieu_tri", "fact_giuong_thay_doi",
        "fact_giuong_hang_ngay_snapshot", "fact_ket_qua_xn", "fact_cdha",
        "fact_phau_thuat", "fact_vat_tu_phau_thuat", "fact_ton_kho_snapshot",
        "dim_loai_su_co", "dim_trang_thai_rca", "dim_phan_tieu_chi_cl",
        "dim_tieu_chi_chat_luong", "dim_ky_danh_gia", "dim_chi_tieu_ksnk",
        "fact_su_co_y_khoa", "fact_danh_gia_tieu_chi_chat_luong",
        "fact_giam_sat_nhiem_khuan",
        "dim_time", "dim_doi_tuong_thanh_toan", "dim_dich_vu_vien_phi",
        "dim_ma_benh_icd10", "dim_trang_thai_hs_bhyt", "dim_dot_dieu_tri",
        "fact_chi_dinh_dich_vu", "fact_thu_ngan", "fact_ra_soat_ho_so_bhyt",
        "fact_ke_hoach_doanh_thu")}

    bn = {r["ma_benh_nhan"] for r in T["dim_benh_nhan"]}
    nv = {r["ma_nhan_vien"] for r in T["dim_nhan_vien"]}
    pb = {r["ma_phong_ban"] for r in T["dim_phong_ban"]}
    giuong = {r["ma_giuong_benh"] for r in T["dim_giuong_benh"]}
    ngay_key = {r["ngay_key"] for r in T["dim_date"]}
    thuoc = {r["ma_thuoc_vtyt"] for r in T["dim_thuoc_vtyt"]}

    kcb, dt = T["fact_kham_chua_benh"], T["fact_dieu_tri"]
    xn, ha = T["fact_ket_qua_xn"], T["fact_cdha"]
    # `fact_phau_thuat` là BẢNG PHẲNG (1 vật tư × 1 ca) từ 28/07/2026 ⇒ khử trùng
    # lặp về cấp ca trước khi kiểm. Kiểm thẳng bảng phẳng thì mọi con số ca mổ bị
    # nhân theo số vật tư, và bất biến "tử vong kèm tai biến" vẫn xanh trong khi
    # tỷ lệ thì sai gấp 6 lần.
    pt_phang = T["fact_phau_thuat"]
    _seen, pt = set(), []
    for r in pt_phang:
        if r["ca_phau_thuat_id"] not in _seen:
            _seen.add(r["ca_phau_thuat_id"]); pt.append(r)
    vt, tk = T["fact_vat_tu_phau_thuat"], T["fact_ton_kho_snapshot"]

    # M10. `TOAN_VIEN` là mã đơn vị ẢO cho phần chấm ở cấp viện — không có trong
    # dim_phong_ban, nên mọi kiểm khoá ngoại của M10 phải cho phép nó. Bỏ sót chỗ
    # này thì hoặc bộ kiểm báo treo khoá oan, hoặc (tệ hơn) người sửa gỡ luôn kiểm
    # khoá ngoại cho xong.
    TOAN_VIEN = "TOAN_VIEN"
    pb_hoac_vien = pb | {TOAN_VIEN}
    sc, dg83, gs = (T["fact_su_co_y_khoa"], T["fact_danh_gia_tieu_chi_chat_luong"],
                    T["fact_giam_sat_nhiem_khuan"])
    tc = {r["ma_tieu_chi"]: r for r in T["dim_tieu_chi_chat_luong"]}
    ct_ksnk = {r["ma_chi_tieu_ksnk"]: r for r in T["dim_chi_tieu_ksnk"]}
    ky_dim = {r["ma_ky"]: r for r in T["dim_ky_danh_gia"]}
    rca_dim = {r["ma_trang_thai"]: r for r in T["dim_trang_thai_rca"]}

    # M06. `cd` là CHI PHÍ phát sinh, `tn` là THỰC THU — hai bảng khác nhau về
    # nghĩa, và chính chỗ chênh giữa chúng là thứ card RPA nói tới. Đừng cộng chung.
    cd, tn = T["fact_chi_dinh_dich_vu"], T["fact_thu_ngan"]
    hs, khdt = T["fact_ra_soat_ho_so_bhyt"], T["fact_ke_hoach_doanh_thu"]
    dvvp = {r["ma_dich_vu"]: r for r in T["dim_dich_vu_vien_phi"]}
    dtkey = {r["doi_tuong_key"] for r in T["dim_doi_tuong_thanh_toan"]}
    icd = {r["ma_benh_ICD10"] for r in T["dim_ma_benh_icd10"]}
    tt_hs = {r["ma_trang_thai_BHYT"]: r for r in T["dim_trang_thai_hs_bhyt"]}
    time_key = {r["time_key"] for r in T["dim_time"]}
    luot_ids = {r["luot_dieu_tri_id"] for r in dt}
    luot_da_ra = {r["luot_dieu_tri_id"] for r in dt if r["time_ra_vien"]}
    dot_scd2 = T["dim_dot_dieu_tri"]

    # ── A. TOÀN VẸN THAM CHIẾU ───────────────────────────────────────────────
    print("A. TOÀN VẸN THAM CHIẾU")
    kiem(all(r["benh_nhan_ma"] in bn for r in kcb), "fact_kham_chua_benh.benh_nhan_ma treo")
    kiem(all(r["ma_phong_ban"] in pb for r in kcb), "fact_kham_chua_benh.ma_phong_ban treo")
    kiem(all(not r["ma_nhan_vien"] or r["ma_nhan_vien"] in nv for r in kcb),
         "fact_kham_chua_benh.ma_nhan_vien treo")
    kiem(all(r["ma_benh_nhan"] in bn for r in dt), "fact_dieu_tri.ma_benh_nhan treo")
    kiem(all(r["ma_giuong_benh"] in giuong for r in dt), "fact_dieu_tri.ma_giuong_benh treo")
    ma_xn = {r["ma_dv_xn"] for r in T["dim_xet_nghiem"]}
    # Lệch tên khoá CỐ Ý: fact dùng `ma_xn`, dim khai `ma_dv_xn` (repository m03 đã
    # xử lý). Kiểm ở đây để lệch tên không âm thầm thành khoá treo.
    kiem(all(r["ma_xn"] in ma_xn for r in xn), "fact_ket_qua_xn.ma_xn ↛ dim_xet_nghiem.ma_dv_xn")
    ma_dv_pt = {r["ma_dv_phau_thuat"] for r in T["dim_dich_vu"]}
    kiem(all(r["ma_dich_vu"] in ma_dv_pt for r in pt),
         "fact_phau_thuat.ma_dich_vu ↛ dim_dich_vu.ma_dv_phau_thuat")
    kiem(all(r["ma_phong_mo"] in {x["ma_phong_mo"] for x in T["dim_phong_mo"]} for r in pt),
         "fact_phau_thuat.ma_phong_mo treo")
    ca_ids = {r["ca_phau_thuat_id"] for r in pt}
    kiem(all(r["ca_phau_thuat_id"] in ca_ids for r in vt), "fact_vat_tu_phau_thuat ↛ ca mổ")
    kiem(all(r["ma_vat_tu"] in {x["ma_vat_tu"] for x in T["dim_vat_tu"]} for r in vt),
         "fact_vat_tu_phau_thuat.ma_vat_tu treo")
    kiem(all(r["ma_thuoc_vtyt"] in thuoc for r in tk), "fact_ton_kho_snapshot.ma_thuoc_vtyt treo")
    kiem(all(r["ma_kho"] in {x["ma_kho"] for x in T["dim_kho"]} for r in tk),
         "fact_ton_kho_snapshot.ma_kho treo")
    kiem(all(r["ngay_key"] in ngay_key for r in tk), "fact_ton_kho_snapshot.ngay_key ↛ dim_date")
    kiem(all(r["ngay_key"] in ngay_key for r in pt), "fact_phau_thuat.ngay_key ↛ dim_date")
    abc = {r["ma_nhom_ABC"] for r in T["dim_phan_nhom_abc"]}
    ven = {r["ma_nhom_VEN"] for r in T["dim_phan_nhom_ven"]}
    kiem(all(not r["ma_nhom_ABC"] or r["ma_nhom_ABC"] in abc for r in T["dim_thuoc_vtyt"]),
         "dim_thuoc_vtyt.ma_nhom_ABC treo")
    kiem(all(not r["ma_nhom_VEN"] or r["ma_nhom_VEN"] in ven for r in T["dim_thuoc_vtyt"]),
         "dim_thuoc_vtyt.ma_nhom_VEN treo")

    # M10. Kiểm RIÊNG cặp khoá LỆCH TÊN `ma_trang_thai_RCA` ↛ `ma_trang_thai`:
    # đây đúng loại lỗi đã vấp hai lần (ma_xn ↔ ma_dv_xn, ma_dich_vu ↔
    # ma_dv_phau_thuat) và nó không có dấu hiệu gì khi sai — LEFT JOIN chỉ trả cột
    # trạng thái rỗng, trông y hệt "sự cố chưa mở RCA".
    kiem(all(r["ma_loai_su_co"] in {x["ma_loai_su_co"] for x in T["dim_loai_su_co"]}
             for r in sc), "fact_su_co_y_khoa.ma_loai_su_co treo")
    kiem(all(not r["ma_trang_thai_RCA"] or r["ma_trang_thai_RCA"] in rca_dim for r in sc),
         "fact_su_co_y_khoa.ma_trang_thai_RCA ↛ dim_trang_thai_rca.ma_trang_thai")
    kiem(all(r["ma_phong_ban"] in pb for r in sc), "fact_su_co_y_khoa.ma_phong_ban treo")
    kiem(all(r["ma_tieu_chi"] in tc for r in dg83),
         "fact_danh_gia_tieu_chi_chat_luong.ma_tieu_chi treo")
    kiem(all(r["ma_ky"] in ky_dim for r in dg83),
         "fact_danh_gia_tieu_chi_chat_luong.ma_ky treo")
    kiem(all(r["ma_phong_ban"] in pb_hoac_vien for r in dg83),
         "fact_danh_gia_tieu_chi_chat_luong.ma_phong_ban treo")
    kiem(all(r["ma_chi_tieu_ksnk"] in ct_ksnk for r in gs),
         "fact_giam_sat_nhiem_khuan.ma_chi_tieu_ksnk treo")
    kiem(all(r["ma_ky"] in ky_dim for r in gs), "fact_giam_sat_nhiem_khuan.ma_ky treo")
    kiem(all(r["ma_phong_ban"] in pb_hoac_vien for r in gs),
         "fact_giam_sat_nhiem_khuan.ma_phong_ban treo")
    phan_cl = {r["ma_phan"] for r in T["dim_phan_tieu_chi_cl"]}
    kiem(all(r["ma_phan"] in phan_cl for r in tc.values()),
         "dim_tieu_chi_chat_luong.ma_phan treo")
    # `ma_phan` trên fact là bản CHÉP từ dim — chép sai thì bộ lọc theo phần trên
    # giao diện ra một tập, còn join qua dim ra tập khác.
    kiem(all(r["ma_phan"] == tc[r["ma_tieu_chi"]]["ma_phan"] for r in dg83),
         "fact_danh_gia: ma_phan không khớp phần của chính tiêu chí đó")

    # M06. Hai fact tiền dùng CHUNG bộ khoá ngoại nên kiểm bằng một vòng: viết
    # tay hai lần là chỗ để một bảng được kiểm chặt hơn bảng kia.
    for ten, rows in (("fact_chi_dinh_dich_vu", cd), ("fact_thu_ngan", tn)):
        kiem(all(r["ma_benh_nhan"] in bn for r in rows), f"{ten}.ma_benh_nhan treo")
        kiem(all(r["ma_phong_ban"] in pb for r in rows), f"{ten}.ma_phong_ban treo")
        kiem(all(not r["ma_nhan_vien"] or r["ma_nhan_vien"] in nv for r in rows),
             f"{ten}.ma_nhan_vien treo")
        kiem(all(not r["ma_dich_vu"] or r["ma_dich_vu"] in dvvp for r in rows),
             f"{ten}.ma_dich_vu ↛ dim_dich_vu_vien_phi")
        kiem(all(r["doi_tuong_key"] in dtkey for r in rows), f"{ten}.doi_tuong_key treo")
        kiem(all(r["date_key"] in ngay_key for r in rows), f"{ten}.date_key ↛ dim_date")
        # `dim_time` chỉ có 24 dòng HH00 — phút khác 0 là join hụt và biểu đồ theo
        # giờ mất cột, im lặng.
        kiem(all(r["time_key"] in time_key for r in rows), f"{ten}.time_key ↛ dim_time")
        kiem(all(not r["luot_dieu_tri_id"] or r["luot_dieu_tri_id"] in luot_ids
                 for r in rows), f"{ten}.luot_dieu_tri_id ↛ fact_dieu_tri")
    kiem(all(r["ma_benh_nhan"] in bn for r in hs), "fact_ra_soat_ho_so_bhyt.ma_benh_nhan treo")
    kiem(all(r["ma_phong_ban"] in pb for r in hs), "fact_ra_soat_ho_so_bhyt.ma_phong_ban treo")
    kiem(all(r["ma_benh_chinh"] in icd for r in hs),
         "fact_ra_soat_ho_so_bhyt.ma_benh_chinh ↛ dim_ma_benh_icd10.ma_benh_ICD10")
    kiem(all(r["trang_thai_hien_tai"] in tt_hs for r in hs),
         "fact_ra_soat_ho_so_bhyt.trang_thai_hien_tai treo")
    kiem(all(r["ma_phong_ban"] in pb for r in khdt), "fact_ke_hoach_doanh_thu.ma_phong_ban treo")
    kiem(all(r["luot_dieu_tri_id"] in luot_ids for r in dot_scd2),
         "dim_dot_dieu_tri.luot_dieu_tri_id ↛ fact_dieu_tri")
    kiem(all(r["benh_nhan_key"] in bn for r in dot_scd2), "dim_dot_dieu_tri.benh_nhan_key treo")

    # ── B. LIÊN THÔNG GIỮA CÁC MODULE ────────────────────────────────────────
    print("B. LIÊN THÔNG M01 → M02 → M03 → M04 → M07")
    kcb_bn = {r["benh_nhan_ma"] for r in kcb}
    noi_tru_bn = {r["ma_benh_nhan"] for r in dt}
    nhap_vien_bn = {r["benh_nhan_ma"] for r in kcb if r["trang_thai_nhap_vien"] == "true"}
    kiem(noi_tru_bn <= kcb_bn, "có bệnh nhân nội trú KHÔNG có lượt khám M01")
    kiem(noi_tru_bn <= nhap_vien_bn,
         "có bệnh nhân nội trú mà lượt khám không đánh dấu trang_thai_nhap_vien")
    kiem({r["ma_benh_nhan"] for r in xn} <= kcb_bn, "có bệnh nhân XN không có lượt khám M01")
    kiem({r["ma_benh_nhan"] for r in ha} <= kcb_bn, "có bệnh nhân CĐHA không có lượt khám M01")

    # Ca mổ phải thuộc bệnh nhân ĐANG NẰM VIỆN, và giờ mổ ≥ giờ nhập viện.
    vao_vien = {r["ma_benh_nhan"]: r["time_nhap_vien_dt"] for r in dt}
    # Ca LỊCH SỬ (mã `PTH…`) chỉ để vẽ xu hướng, không thuộc đợt nội trú đang mở
    # — loại ra khỏi bất biến "giờ mổ ≥ giờ nhập viện", nếu không thì một ca mổ
    # 3 tuần trước bị đem so với lần nhập viện tuần này và luôn báo sai.
    ca_dot_nay = [r for r in pt if not r["ca_phau_thuat_id"].startswith("PTH")]
    ca_gan_noi_tru = [r for r in ca_dot_nay if r["benh_nhan_ma"] in noi_tru_bn]
    kiem(len(ca_gan_noi_tru) == len(ca_dot_nay),
         f"chỉ {len(ca_gan_noi_tru)}/{len(ca_dot_nay)} ca mổ của đợt này gắn được với nội trú")
    kiem(all(r["time_bat_dau_phau_thuat"] >= vao_vien[r["benh_nhan_ma"]]
             for r in ca_gan_noi_tru if r["benh_nhan_ma"] in vao_vien),
         "có ca mổ BẮT ĐẦU TRƯỚC giờ nhập viện")

    # M04 ↔ M07: vật tư ca mổ phải nằm TRONG danh mục kho — đây là mối nối.
    vt_ma = {r["ma_vat_tu"] for r in vt}
    kiem(vt_ma <= thuoc,
         f"vật tư ca mổ KHÔNG có trong danh mục kho M07: {sorted(vt_ma - thuoc)}")

    # M06 nối vào phần còn lại ở BA chỗ, và cả ba đều phải kiểm — doanh thu tách
    # rời hoạt động là đúng thứ bộ seed này sinh ra để chặn.
    kiem({r["ma_benh_nhan"] for r in tn} <= kcb_bn,
         "có bệnh nhân THU TIỀN mà không có lượt khám M01")
    kiem({r["ma_benh_nhan"] for r in cd} <= kcb_bn,
         "có bệnh nhân CHỈ ĐỊNH DỊCH VỤ mà không có lượt khám M01")
    # Mã dịch vụ Thuốc/VT dùng LẠI danh mục kho M07 — nếu không thì "thuốc bán ra"
    # và "thuốc xuất kho" là hai bộ mã rời nhau và không đối chiếu được dòng nào.
    dv_kho = {m for m, r in dvvp.items() if r["loai_dich_vu"] in ("Thuốc", "VT")}
    kiem(dv_kho <= thuoc,
         f"dịch vụ Thuốc/VT của M06 không có trong danh mục kho M07: {sorted(dv_kho - thuoc)}")
    # Mọi ca mổ phải có dòng chi phí PTTT — không thì "chi phí ca mổ" của M06 và
    # "số ca mổ" của M04 nói hai chuyện khác nhau.
    cd_pttt = {r["id_chi_dinh"] for r in cd if dvvp[r["ma_dich_vu"]]["loai_dich_vu"] == "PTTT"}
    kiem(len(cd_pttt) == len(pt),
         f"chỉ định PTTT {len(cd_pttt)} ≠ số ca mổ {len(pt)}")
    # DOANH THU NỘI TRÚ CHỈ Ở ĐỢT ĐÃ RA VIỆN. Ghi nhận doanh thu cho ca còn nằm là
    # ghi nhận tiền chưa quyết toán — con số phình lên mà không có gì báo.
    kiem(all(r["luot_dieu_tri_id"] in luot_da_ra for r in tn
             if r["la_doanh_thu"] == "true" and r["luot_dieu_tri_id"]),
         "M06: có doanh thu nội trú của đợt CHƯA ra viện")

    # ── C. ĐỘ PHỦ TRẠNG THÁI ─────────────────────────────────────────────────
    print("C. ĐỘ PHỦ TRẠNG THÁI")

    def phu(rows, col, can, ten):
        co = {r[col] for r in rows}
        thieu = set(can) - co
        kiem(not thieu, f"{ten}: THIẾU trạng thái {sorted(thieu)}")

    ngay_chot = max(r["ngay_key"] for r in tk)
    hom_nay = [r for r in kcb if r["so_kham_benh_id"].startswith(
        "SK" + max(x["so_kham_benh_id"][2:10] for x in kcb))]
    phu(hom_nay, "trang_thai_kham_id", {"1", "2", "3"}, "M01 trạng thái khám")
    phu(hom_nay, "trang_thai_xn_id", {"1", "2", "3", "4", "5", "6"}, "M01 trạng thái XN")
    phu(hom_nay, "ma_tt_thanh_toan", {"1", "2", "3"}, "M01 trạng thái thanh toán")
    kiem(any(r["is_ca_cap_cuu"] == "true" and r["is_phan_cong_KCB"] == "false"
             and not r["ma_nhan_vien"] for r in hom_nay),
         "M01: không có ca CẤP CỨU CHƯA PHÂN CÔNG (/emergency-unassigned rỗng)")
    kiem(any(r["trang_thai_nhap_vien"] == "true" for r in hom_nay), "M01: không ca nào nhập viện")

    phu(dt, "trang_thai", {"0", "1"}, "M02 trạng thái điều trị")
    kiem(any(r["is_nguy_kich"] == "true" for r in dt), "M02: không có ca NGUY KỊCH")
    kiem(any(not r["time_ra_vien"] for r in dt), "M02: không có ca ĐANG NẰM")
    kiem(any(r["time_ra_vien"] for r in dt), "M02: không có ca ĐÃ RA VIỆN")
    phu(T["fact_giuong_thay_doi"], "loai_su_kien_giuong_id", {"1", "2", "3"},
        "M02 loại sự kiện giường")
    phu(T["fact_giuong_hang_ngay_snapshot"], "da_su_dung_flag", {"true", "false"},
        "M02 cờ giường đã dùng")

    phu(xn, "ma_trang_thai_cls", {"TT_XN_CD", "TT_XN_LM", "TT_XN_TH", "TT_XN_KQ"},
        "M03 trạng thái XN")
    kiem(any(r["is_critical"] == "true" for r in xn), "M03: không có KQ CRITICAL")
    kiem(any(r["is_abnormal"] == "true" for r in xn), "M03: không có KQ BẤT THƯỜNG")
    kiem(any(r["gia_tri_text"] for r in xn), "M03: không có XN định tính (gia_tri_text)")
    kiem({r["ma_nhom_xn"] for r in T["dim_xet_nghiem"]
          if r["ma_dv_xn"] in {x["ma_xn"] for x in xn}} == {"NHOM_HH", "NHOM_SH", "NHOM_VS"},
         "M03: 3 nhóm XN (HH/SH/VS) không đủ mặt trong kết quả")
    # ĐỦ BA bậc. Bản đầu chỉ đòi 2 nên `TT_HA_CD` vắng mặt mà bộ kiểm vẫn xanh,
    # trong khi card "Hàng chờ CĐHA" trên dashboard hiện 0 — bất biến lỏng hơn
    # thứ giao diện thật sự đọc thì nó không chặn được gì.
    phu(ha, "ma_trang_thai", {"TT_HA_CD", "TT_HA_TH", "TT_HA_KQ"}, "M03 trạng thái CĐHA")
    phu(ha, "ma_modality", {"MOD_CT", "MOD_MRI", "MOD_XQ"}, "M03 modality CĐHA")
    # ĐỦ THEO TỔ HỢP, không chỉ theo từng chiều. Card TAT của M03 tính trên ca ĐÃ
    # TRẢ KQ của MỘT modality, nên "có đủ 3 modality" + "có đủ 3 bậc" vẫn có thể
    # ra TAT = 0 nếu hai chiều đó khoá pha nhau — đã vấp đúng vậy: CT luôn rơi vào
    # bậc chưa chụp.
    for m in ("MOD_CT", "MOD_MRI", "MOD_XQ"):
        kiem(any(r["ma_modality"] == m and r["ma_trang_thai"] == "TT_HA_KQ" for r in ha),
             f"M03: {m} không có ca ĐÃ TRẢ KQ → card TAT của nó ra 0")
    kiem(any(r["ma_modality"] == "MOD_CT" and r["ma_trang_thai"] == "TT_HA_CD" for r in ha),
         "M03: CT không có ca đang chờ → card 'Hàng chờ CT' ra 0")

    phu(pt, "ma_tt_tai_bien", {"0", "1", "2", "3"}, "M04 mã tai biến")
    phu(pt, "ma_tinh_trang_tv", {"0", "1", "2"}, "M04 mã tử vong")
    phu(pt, "ma_trang_thai_phong_mo", {"1", "2", "3"}, "M04 trạng thái phòng mổ")
    kiem(any(not r["time_ket_thuc_phau_thuat"] for r in pt), "M04: không có ca ĐANG MỔ")
    kiem(all(r["ma_tt_tai_bien"] != "0" for r in pt if r["ma_tinh_trang_tv"] != "0"),
         "M04: có ca tử vong mà tai biến = 0 (mâu thuẫn)")

    # ĐỘ PHỦ Ở CẤP NGÀY BÁO CÁO, không chỉ cấp bảng.
    #
    # Ba kiểm dưới đây được thêm sau khi bộ kiểm BÁO XANH nhưng dashboard vẫn hiện
    # "Tai biến = 0 · Tử vong = 0": dữ liệu CÓ 3 ca tai biến và 2 ca tử vong, chỉ
    # là chúng rơi vào hôm kia. Repository m03/m04 neo mọi card theo NGÀY MỚI NHẤT
    # CÓ DỮ LIỆU, nên "tồn tại trong bảng" chưa đủ — phải tồn tại TRONG NGÀY ĐÓ.
    # Bài học: bất biến phải kiểm ở đúng cái lát cắt mà giao diện đọc.
    ngay_mo = max(r["ngay_key"] for r in pt)
    mo_hom_nay = [r for r in pt if r["ngay_key"] == ngay_mo]
    kiem(any(r["ma_tt_tai_bien"] != "0" for r in mo_hom_nay),
         "M04: NGÀY BÁO CÁO không có ca tai biến nào → card 'Tai biến' hiện 0")
    kiem(any(r["ma_tinh_trang_tv"] != "0" for r in mo_hom_nay),
         "M04: NGÀY BÁO CÁO không có ca tử vong nào → card 'Tử vong' hiện 0")
    kiem(any(not r["time_ket_thuc_phau_thuat"] for r in mo_hom_nay),
         "M04: NGÀY BÁO CÁO không có ca đang mổ")
    kiem(any(r["ma_trang_thai"] == "TT_HA_CD" for r in ha),
         "M03: không có CĐHA ở bậc 'đã chỉ định' → hàng chờ CĐHA rỗng")

    # Tỷ lệ cấp cứu phải HỢP LÝ. Không có trần thì dễ bật cờ cấp cứu cho cả khối
    # nội trú (bản đầu ra 31/50 = 62% lượt khám là cấp cứu — không viện nào vậy).
    cc = sum(1 for r in hom_nay if r["is_ca_cap_cuu"] == "true")
    kiem(0 < cc <= len(hom_nay) * 0.35,
         f"M01: tỷ lệ cấp cứu {cc}/{len(hom_nay)} nằm ngoài khoảng hợp lý (0 < x ≤ 35%)")

    dtv = T["dim_thuoc_vtyt"]
    ton = defaultdict(float)
    for r in tk:
        if r["ngay_key"] == ngay_chot:
            ton[r["ma_thuoc_vtyt"]] += float(r["sl_ton_kho"] or 0)
    tt = Counter()
    for d in dtv:
        t, mn = ton.get(d["ma_thuoc_vtyt"], 0), float(d["sl_ton_min"] or 0)
        tt["OUT" if t <= 0 else ("LOW" if t < mn else "OK")] += 1
    kiem(tt["OUT"] and tt["LOW"] and tt["OK"],
         f"M07: thiếu trạng thái tồn ({dict(tt)})")
    kiem({d["ma_nhom_ABC"] for d in dtv} == {"A", "B", "C", ""},
         "M07: ABC không phủ đủ A/B/C + chưa phân loại")
    kiem({d["ma_nhom_VEN"] for d in dtv} == {"V", "E", "N"}, "M07: VEN không phủ đủ V/E/N")
    kiem({d["co_dau_thau"] for d in dtv} == {"true", "false"},
         "M07: không phủ cả trong thầu lẫn ngoài thầu")
    nc = date.fromisoformat(f"{ngay_chot[:4]}-{ngay_chot[4:6]}-{ngay_chot[6:]}")
    con = [r for r in tk if r["ngay_key"] == ngay_chot and float(r["sl_ton_kho"] or 0) > 0]
    ngay_con = [(date.fromisoformat(r["han_su_dung"]) - nc).days for r in con if r["han_su_dung"]]
    kiem(any(0 <= x <= 30 for x in ngay_con), "M07: không có lô CẬN DATE (≤30 ngày)")
    kiem(any(x < 0 for x in ngay_con), "M07: không có lô ĐÃ QUÁ HẠN")
    kiem(any(x > 30 for x in ngay_con), "M07: không có lô hạn còn dài")
    kiem(len({r["ma_kho"] for r in tk}) >= 3, "M07: không dùng đủ 3 kho")
    kiem(any(len({r["so_lo"] for r in tk if r["ma_thuoc_vtyt"] == m
                  and r["ngay_key"] == ngay_chot}) > 1 for m in thuoc),
         "M07: không mặt hàng nào có NHIỀU LÔ (bẫy 'tồn là tổng các dòng' không test được)")

    # M10. ĐỘ PHỦ Ở ĐÚNG LÁT CẮT MÀ GIAO DIỆN ĐỌC — bài học của M04 ở trên: mọi
    # widget M10 neo theo KỲ MỚI NHẤT CÓ DỮ LIỆU (quý với 83 tiêu chí, tháng với
    # KSNK, tháng ghi nhận với sự cố), nên "tồn tại trong bảng" là chưa đủ.
    def _ky_moi(rows, loai):
        ds = [r["ma_ky"] for r in rows if ky_dim[r["ma_ky"]]["loai_ky"] == loai]
        return max(ds, key=lambda k: (int(ky_dim[k]["nam"]), int(ky_dim[k]["so_ky"]))) if ds else None

    kiem(len(tc) == 83, f"M10: bộ tiêu chí có {len(tc)} dòng, phải đúng 83")
    kiem({r["ma_phan"]: int(r["so_tieu_chi"]) for r in T["dim_phan_tieu_chi_cl"]}
         == {"A": 19, "B": 14, "C": 35, "D": 11, "E": 4},
         "M10: số tiêu chí mỗi phần không khớp QĐ6858 (A19/B14/C35/D11/E4)")
    kiem(sum(1 for r in tc.values() if r["la_tieu_chi_dac_thu"] == "true") == 4,
         "M10: phải có đúng 4 tiêu chí đặc thù chuyên khoa (phần E)")
    quy_ds = {r["ma_ky"] for r in dg83}
    kiem(len(quy_ds) >= 2,
         "M10: dưới 2 kỳ đánh giá → card 83 tiêu chí không so được với kỳ trước")
    ky_83 = _ky_moi(dg83, "QUY")
    dg_moi = [r for r in dg83 if r["ma_ky"] == ky_83]
    kiem(len(dg_moi) == 83, f"M10: kỳ {ky_83} chỉ chấm {len(dg_moi)}/83 tiêu chí")
    kiem(any(r["co_du_lieu"] == "false" for r in dg_moi),
         "M10: kỳ mới nhất không có tiêu chí nào co_du_lieu=0 → nhánh loại khỏi "
         "mẫu số không bao giờ chạy")
    kiem(len({r["nguon_du_lieu"] for r in dg_moi}) >= 2,
         "M10: chỉ một nguồn số liệu → không phân biệt được tự động với nhập tay")

    ky_ksnk = _ky_moi(gs, "THANG")
    gs_moi = [r for r in gs if r["ma_ky"] == ky_ksnk]
    kiem({r["ma_chi_tieu_ksnk"] for r in gs_moi} == set(ct_ksnk),
         "M10: kỳ KSNK mới nhất thiếu chỉ tiêu → biểu đồ KSNK khuyết cột")
    kiem(any(r["dat_nguong"] == "false" for r in gs),
         "M10: không dòng KSNK nào vượt ngưỡng → đường ngưỡng trên biểu đồ vô nghĩa")
    kiem(any(r["dat_nguong"] == "true" for r in gs_moi),
         "M10: kỳ mới nhất không dòng nào đạt ngưỡng")
    kiem(any(not r["nguong_ap_dung"] for r in gs),
         "M10: mọi dòng đều gửi nguong_ap_dung → nhánh lùi về ngưỡng dim không chạy")
    kiem({c["chieu_tot"] for c in ct_ksnk.values()} == {"THAP_TOT", "CAO_TOT"},
         "M10: thiếu chỉ tiêu CHIỀU NGƯỢC (CAO_TOT) → lỗi tô màu ngược không test được")
    kiem(any(c["nhom_chi_tieu"] == "TUAN_THU" for c in ct_ksnk.values())
         and any(c["nhom_chi_tieu"] == "THIET_BI" for c in ct_ksnk.values()),
         "M10: thiếu nhóm chỉ tiêu → bộ lọc nhóm của HAI Rate không test được")

    thang_sc = max(r["time_ghi_nhan_su_co"][:7] for r in sc)
    sc_moi = [r for r in sc if r["time_ghi_nhan_su_co"][:7] == thang_sc]
    phu(sc_moi, "ma_loai_su_co", {"NC0", "NC1", "NC2", "NC3"}, "M10 mức NC trong tháng")
    phu(sc_moi, "ma_trang_thai_RCA", set(rca_dim), "M10 trạng thái RCA trong tháng")
    kiem(any(r["phan_loai_su_co"] == "Near-miss" for r in sc_moi)
         and any(r["phan_loai_su_co"] == "Sự cố" for r in sc_moi),
         "M10: tháng neo thiếu một trong hai phân loại Sự cố / Near-miss")
    da_dong = {m for m, r in rca_dim.items() if r["la_da_dong"] == "true"}
    kiem(any(r["ma_trang_thai_RCA"] in da_dong for r in sc_moi),
         "M10: tháng neo không có hồ sơ ĐÃ ĐÓNG → ô deadline 'DONE' không bao giờ hiện")
    kiem(any(r["ma_trang_thai_RCA"] not in da_dong
             and r["time_deadline_xu_ly"] < f"{ANCHOR_ISO}T00:00:00" for r in sc),
         "M10: không có hồ sơ QUÁ HẠN chưa đóng → quy tắc tô màu quá hạn không chạy")

    # M06. ĐỘ PHỦ Ở ĐÚNG LÁT CẮT GIAO DIỆN ĐỌC: card doanh thu neo theo NGÀY NEO,
    # không theo "có trong bảng" — cùng bài học đã ghi cho M04 ở trên.
    ngay_neo_key = ANCHOR_ISO.replace("-", "")
    dt_hom_nay = [r for r in tn if r["la_doanh_thu"] == "true"
                  and r["date_key"] == ngay_neo_key]
    kiem(dt_hom_nay, "M06: NGÀY NEO không có doanh thu nào → card 'Doanh thu hôm nay' = 0")
    kiem(len({r["time_key"] for r in dt_hom_nay}) >= 3,
         "M06: doanh thu ngày neo dồn vào dưới 3 khung giờ → biểu đồ theo giờ vô nghĩa")
    kiem(len({r["doi_tuong_key"] for r in dt_hom_nay}) >= 3,
         "M06: ngày neo thiếu đối tượng thanh toán → biểu đồ cơ cấu chỉ còn 1-2 miếng")
    phu(tn, "loai_phieu", {"Thu tiền", "Tạm ứng", "Hoàn ứng", "Miễn giảm"},
        "M06 loại phiếu thu")
    phu(list(dvvp.values()), "loai_dich_vu",
        {"Khám", "CLS", "Thuốc", "VT", "Giường", "PTTT"}, "M06 loại dịch vụ")
    phu(hs, "trang_thai_hien_tai", set(tt_hs), "M06 trạng thái hồ sơ BHYT")
    kiem(any(r["kq_ra_soat"] != "OK" and r["time_doi_soat"][:10] == ANCHOR_ISO for r in hs),
         "M06: không hồ sơ nào ĐỐI SOÁT HÔM NAY có lỗi RPA → card 'Sai lệch RPA' = 0")
    co_kq = [r for r in hs if tt_hs[r["trang_thai_hien_tai"]]["la_ket_qua_cuoi"] == "true"]
    kiem(len(co_kq) >= 20,
         f"M06: chỉ {len(co_kq)} hồ sơ đã có kết quả BHXH → denial rate / days in A/R "
         f"có mẫu số quá mỏng")
    kiem(any(r["trang_thai_hien_tai"] == "TU_CHOI" for r in hs),
         "M06: không hồ sơ nào BỊ TỪ CHỐI → denial rate luôn 0, không phân biệt được với lỗi")
    kiem(any(r["lan_nop_dau"] == "false" for r in hs),
         "M06: mọi hồ sơ đều là lần nộp đầu → clean claim rate luôn 100%")
    kiem(len({r["thang_key"] for r in khdt}) >= 2,
         "M06: kế hoạch doanh thu chỉ có 1 tháng → reset lệch tháng là mất mẫu số")
    kiem(ngay_neo_key[:6] in {r["thang_key"] for r in khdt},
         "M06: THÁNG NEO không có kế hoạch → card '% kế hoạch' hiện '—'")

    # ── D. NHẤT QUÁN NỘI TẠI ─────────────────────────────────────────────────
    print("D. NHẤT QUÁN NỘI TẠI")
    kiem(all(bool(r["time_hoan_thanh"]) == (r["trang_thai_kham_id"] == "3") for r in hom_nay),
         "M01: trang_thai_kham_id=3 không khớp sự tồn tại của time_hoan_thanh")
    kiem(all(not r["time_bat_dau_kham"] or r["time_bat_dau_kham"] >= r["time_dang_ky_kham"]
             for r in kcb), "M01: có ca BẮT ĐẦU KHÁM trước khi ĐĂNG KÝ")
    kiem(all(bool(r["t_tra_kq"]) == (r["ma_trang_thai_cls"] == "TT_XN_KQ") for r in xn),
         "M03: trạng thái 'đã trả KQ' không khớp mốc t_tra_kq")
    kiem(all(not r["tat_phut"] or int(r["tat_phut"]) > 0 for r in xn), "M03: TAT âm hoặc = 0")
    kiem(all(r["ngay_key"] == r["time_bat_dau_phau_thuat"][:10].replace("-", "") for r in pt),
         "M04: ngay_key không khớp time_bat_dau_phau_thuat")
    kiem(all(not r["time_ket_thuc_phau_thuat"]
             or r["time_ket_thuc_phau_thuat"] > r["time_bat_dau_phau_thuat"] for r in pt),
         "M04: có ca KẾT THÚC trước khi BẮT ĐẦU")
    kiem(all(r["time_ket_thuc_phau_thuat"][:10] == r["time_bat_dau_phau_thuat"][:10]
             for r in pt if r["time_ket_thuc_phau_thuat"]),
         "M04: có ca mổ VẮT QUA NỬA ĐÊM (ngay_key sẽ lệch một ngày)")
    dung = {(r["ca_phau_thuat_id"], r["ma_vat_tu"]) for r in vt}
    kiem(len(dung) == len(vt), "M04: một vật tư xuất hiện 2 dòng trong cùng một ca")

    # Giường: mỗi giường TỐI ĐA một lượt đang nằm; is_su_dung khớp đúng tập đó.
    dang_nam = [r["ma_giuong_benh"] for r in dt if not r["time_ra_vien"]]
    kiem(len(dang_nam) == len(set(dang_nam)), "M02: một giường có HAI bệnh nhân cùng lúc")
    is_dung = {r["ma_giuong_benh"] for r in T["dim_giuong_benh"] if r["is_su_dung"] == "true"}
    kiem(is_dung == set(dang_nam), "M02: dim_giuong_benh.is_su_dung lệch tập giường đang nằm")

    # M07: tồn giảm dần về ngày chốt mới nhất, và khớp tiêu hao của M04.
    chuoi = defaultdict(dict)
    for r in tk:
        chuoi[(r["ma_kho"], r["ma_thuoc_vtyt"], r["so_lo"])][r["ngay_key"]] = float(r["sl_ton_kho"])
    kiem(all(all(v[d] >= v[d2] for d, d2 in zip(sorted(v), sorted(v)[1:])) for v in chuoi.values()),
         "M07: tồn TĂNG theo thời gian (kho không tự sinh hàng)")
    khoa_ghep = Counter((r["ngay_key"], r["ma_kho"], r["ma_thuoc_vtyt"], r["so_lo"]) for r in tk)
    kiem(all(n == 1 for n in khoa_ghep.values()), "M07: khoá ghép fact_ton_kho_snapshot bị trùng")

    ngay_ca = {r["ca_phau_thuat_id"]: r["time_bat_dau_phau_thuat"][:10] for r in pt}
    tieu_hao = defaultdict(int)
    for r in vt:
        d = ngay_ca.get(r["ca_phau_thuat_id"])
        if d and d.replace("-", "") == ngay_chot:
            tieu_hao[r["ma_vat_tu"]] += int(r["so_luong"])
    lech = []
    for ma, sl in tieu_hao.items():
        cs = [v for k, v in chuoi.items() if k[1] == ma]
        giam = sum(sorted(v.items())[-2][1] - sorted(v.items())[-1][1] for v in cs if len(v) >= 2)
        if abs(giam - sl) > 0.5:
            lech.append(f"{ma}: tiêu hao {sl} nhưng tồn giảm {giam}")
    kiem(not lech, "M07 ↔ M04: tồn giảm KHÔNG khớp vật tư đã tiêu hao — " + "; ".join(lech[:3]))

    # Bất biến riêng của bảng phẳng fact_phau_thuat.
    #
    # ĐÃ DI CHUYỂN LÊN TRƯỚC KHỐI KẾT LUẬN (29/07/2026): trước đây 3 kiểm này nằm
    # SAU `if LOI: return 1`, nên khi chúng vỡ mà mọi kiểm khác đều đạt thì hàm
    # vẫn in "TẤT CẢ BẤT BIẾN ĐỀU ĐẠT" và trả 0 — một bộ kiểm im lặng nuốt chính
    # kết quả của mình.
    kiem(len(pt_phang) >= len(pt), "fact_phau_thuat phẳng ít dòng hơn số ca (vô lý)")
    kiem(all(not r["ma_vtth_phong_mo"] or r["ma_vtth_phong_mo"] in thuoc for r in pt_phang),
         "fact_phau_thuat.ma_vtth_phong_mo ↛ danh mục kho M07")
    _bo = {(r["ca_phau_thuat_id"], r["ma_vtth_phong_mo"]) for r in pt_phang}
    kiem(len(_bo) == len(pt_phang),
         "fact_phau_thuat: khoá ghép (ca, ma_vtth) bị TRÙNG")

    # ── M10: nhất quán nội tại ───────────────────────────────────────────────
    #
    # `phan_loai_su_co` là cột DẪN XUẤT được lưu tường minh (xem docstring
    # FactSuCoYKhoa). Lưu cột dẫn xuất mà không kiểm thì nó sẽ trôi khỏi cột gốc,
    # và bảng trên màn hình nói một đằng, card đếm theo NC nói một nẻo.
    kiem(all((r["phan_loai_su_co"] == "Near-miss") == (r["ma_loai_su_co"] == "NC0")
             for r in sc),
         "M10: phan_loai_su_co không khớp quy ước NC0 = Near-miss")
    kiem(all(r["time_deadline_xu_ly"] > r["time_ghi_nhan_su_co"] for r in sc),
         "M10: có sự cố có HẠN XỬ LÝ trước mốc ghi nhận")
    kiem(len({r["id_su_co"] for r in sc}) == len(sc), "M10: id_su_co bị trùng")

    # Điểm phải nằm trong thang của CHÍNH tiêu chí đó, không phải trong [1,5] cứng.
    kiem(all(not r["diem_danh_gia"]
             or 1 <= float(r["diem_danh_gia"]) <= int(tc[r["ma_tieu_chi"]]["diem_toi_da"])
             for r in dg83),
         "M10: có điểm đánh giá nằm ngoài thang điểm của tiêu chí")
    kiem(all(bool(r["diem_danh_gia"]) == (r["co_du_lieu"] == "true") for r in dg83),
         "M10: co_du_lieu không khớp sự tồn tại của diem_danh_gia")
    _k83 = Counter((r["ma_ky"], r["ma_tieu_chi"], r["ma_phong_ban"]) for r in dg83)
    kiem(all(n == 1 for n in _k83.values()),
         "M10: khoá ghép fact_danh_gia_tieu_chi_chat_luong bị TRÙNG (upsert sẽ nuốt dòng)")
    _kgs = Counter((r["ma_ky"], r["ma_chi_tieu_ksnk"], r["ma_phong_ban"]) for r in gs)
    kiem(all(n == 1 for n in _kgs.values()),
         "M10: khoá ghép fact_giam_sat_nhiem_khuan bị TRÙNG")

    # TỶ LỆ PHẢI TÍNH LẠI ĐƯỢC TỪ TỬ/MẪU. Đây là bất biến quan trọng nhất của
    # KSNK: `ty_le` do bên gửi tính, còn mọi phép gộp lên khoa/toàn viện đều phải
    # tính lại từ cặp tử/mẫu (tỷ lệ là số PHI CỘNG). Hai bên lệch nhau nghĩa là
    # bên gửi hiểu khác định nghĩa mẫu số — thà thấy ở đây.
    lech_ty_le = [f"{r['ma_ky']}/{r['ma_chi_tieu_ksnk']}/{r['ma_phong_ban']}"
                  for r in gs
                  if r["so_ngay_nguy_co"] and float(r["ty_le"] or 0) != round(
                      int(r["so_ca_nhiem_khuan"]) / int(r["so_ngay_nguy_co"])
                      * int(ct_ksnk[r["ma_chi_tieu_ksnk"]]["he_so_quy_doi"]), 3)]
    kiem(not lech_ty_le,
         "M10: ty_le không khớp tử/mẫu × hệ số — " + "; ".join(lech_ty_le[:3]))
    kiem(all(int(r["so_ngay_nguy_co"] or 0) > 0 for r in gs),
         "M10: có dòng KSNK MẪU SỐ = 0 (chia cho 0)")
    kiem(all(int(r["so_ca_nhiem_khuan"] or 0) <= int(r["so_ngay_nguy_co"] or 0) for r in gs),
         "M10: có dòng KSNK tử số LỚN HƠN mẫu số")
    # `dat_nguong` phải khớp CHIỀU TỐT của chỉ tiêu. Nếu bên gửi so ngược chiều thì
    # vệ sinh tay 87% (rất tốt) bị đánh là không đạt — và không có gì báo.
    lech_dat = []
    for r in gs:
        c = ct_ksnk[r["ma_chi_tieu_ksnk"]]
        nguong = float(r["nguong_ap_dung"] or c["nguong_noi_bo"]
                       or c["nguong_khuyen_cao_who"] or 0)
        ty = float(r["ty_le"] or 0)
        dung = (ty <= nguong) if c["chieu_tot"] == "THAP_TOT" else (ty >= nguong)
        if (r["dat_nguong"] == "true") != dung:
            lech_dat.append(f"{r['ma_ky']}/{r['ma_chi_tieu_ksnk']}")
    kiem(not lech_dat, "M10: dat_nguong so SAI CHIỀU — " + "; ".join(lech_dat[:3]))

    # ── M06: nhất quán nội tại ───────────────────────────────────────────────
    #
    # SÁU CỘT TIỀN CỦA `fact_thu_ngan` PHẢI CỘNG ĐÚNG. Đây là bất biến quan trọng
    # nhất của bảng: chúng là sáu cột RIÊNG chứ không phải một cột và năm cột dẫn
    # xuất, nên chỉ cần một lần làm tròn lệch là báo cáo BHYT và báo cáo doanh thu
    # cộng ra hai con số khác nhau — mà không phép kiểm nào của SQL bắt được.
    #
    # `bh_tu_tra` thêm 03/08/2026 (quỹ BHYT ≠ bảo hiểm tư nhân). CSV cũ chưa có cột
    # này nên đọc bằng `.get(..., 0)` — thiếu cột là dữ liệu cũ, không phải hỏng.
    def _f(r, k):
        return float(r.get(k) or 0)

    lech_tien = [r["id_thu_ngan"] for r in tn
                 if abs(_f(r, "thanh_tien") - _f(r, "bhyt_tra") - _f(r, "bh_tu_tra")
                        - _f(r, "bncct") - _f(r, "bntt")) > 0.5
                 or abs(_f(r, "bn_tra") - _f(r, "bncct") - _f(r, "bntt")) > 0.5]
    kiem(not lech_tien,
         "M06: thanh_tien ≠ bhyt_tra + bh_tu_tra + bncct + bntt "
         "(hoặc bn_tra ≠ bncct + bntt) — " + "; ".join(lech_tien[:3]))

    # QUỸ BHYT VÀ BẢO HIỂM TƯ NHÂN KHÔNG ĐƯỢC LẪN VÀO NHAU (03/08/2026). Đây chính
    # là lỗi đã lọt ra production: phiếu của đối tượng "BH tư nhân" mang `bhyt_tra`
    # khác 0, làm cột "Phần BHYT" trên dashboard cộng thêm 60,15 triệu không phải
    # của quỹ BHYT. Bất biến này chặn nó tái diễn.
    dt_bhyt = {r["doi_tuong_key"] for r in T["dim_doi_tuong_thanh_toan"]
               if (r.get("ten_doi_tuong") or "").strip() == "BHYT"}
    lan_bh = [r["id_thu_ngan"] for r in tn
              if (r["doi_tuong_key"] not in dt_bhyt and _f(r, "bhyt_tra") > 0)
              or (r["doi_tuong_key"] in dt_bhyt and _f(r, "bh_tu_tra") > 0)]
    kiem(not lan_bh,
         "M06: tiền quỹ BHYT lẫn với bảo hiểm tư nhân (bhyt_tra khác 0 ở đối tượng "
         "không phải BHYT, hoặc ngược lại) — " + "; ".join(lan_bh[:3]))
    # Cột DẪN XUẤT được lưu tường minh ⇒ phải canh, đúng như `phan_loai_su_co` của
    # M10: trôi khỏi cột gốc thì mọi con số doanh thu sai mà bảng vẫn hiện bình thường.
    kiem(all((r["la_doanh_thu"] == "true") == (r["loai_phieu"] == "Thu tiền") for r in tn),
         "M06: la_doanh_thu không khớp quy ước (chỉ 'Thu tiền' mới là doanh thu)")
    kiem(all(float(r["thanh_tien"]) >= 0 for r in tn), "M06: có dòng thu tiền ÂM")
    lech_cd = [r["id_chi_dinh"] for r in cd
               if abs(float(r["thanh_tien"])
                      - round(float(r["so_luong"]) * float(r["don_gia"]))) > 0.5]
    kiem(not lech_cd, "M06: thanh_tien ≠ so_luong × don_gia — " + "; ".join(lech_cd[:3]))
    # ĐƠN GIÁ ÁP DỤNG = giá chuẩn của danh mục × HỆ SỐ CỦA ĐỐI TƯỢNG THANH TOÁN.
    #
    # Bất biến này SIẾT LẠI chứ không nới ra (04/08/2026). Bản cũ đòi
    # `don_gia == don_gia_chuan` cho mọi dòng — đúng khi mọi bệnh nhân cùng một giá,
    # nhưng chính nó là thứ cấm nhóm "Dịch vụ" có giá theo yêu cầu, và khiến bệnh
    # nhân dịch vụ rẻ hơn viện phí thường trên biểu đồ cơ cấu doanh thu.
    #
    # Nay kiểm ĐÚNG hệ số: sai hệ số, quên nhân, hay nhân nhầm đối tượng đều vỡ ở
    # đây. Bỏ hẳn phép kiểm này thì bộ sinh lấy nhầm bảng giá cũng không ai biết.
    lech_gia = [
        f"{r['id_chi_dinh']} ({r['ma_dich_vu']}, đối tượng {r['doi_tuong_key']})"
        for r in cd
        if abs(
            float(r["don_gia"])
            - round(
                float(dvvp[r["ma_dich_vu"]]["don_gia_chuan"])
                * HE_SO_GIA[int(r["doi_tuong_key"])]
            )
        )
        > 0.5
    ]
    kiem(not lech_gia,
         "M06: don_gia ≠ don_gia_chuan × hệ số giá của đối tượng — " + "; ".join(lech_gia[:3]))

    # Nhóm giá theo yêu cầu PHẢI đắt hơn khung nhà nước — đó là lý do nó tồn tại.
    # Kiểm trên ĐƠN GIÁ CÙNG MỘT DỊCH VỤ, không kiểm trên trung bình mỗi phiếu:
    # trung bình phụ thuộc nhóm ấy dùng dịch vụ nào, nên nó có thể thấp hơn một cách
    # hợp lệ và không nói lên điều gì về bảng giá.
    kiem(HE_SO_GIA[DT_DICH_VU] > HE_SO_GIA[DT_VIEN_PHI]
         and HE_SO_GIA[DT_BH_TU] > HE_SO_GIA[DT_VIEN_PHI],
         "M06: hệ số giá nhóm theo yêu cầu (Dịch vụ / BH tư nhân) không cao hơn "
         "khung nhà nước — biểu đồ cơ cấu doanh thu sẽ nói ngược thực tế")
    kiem(all(r["id_chi_dinh"][2:10] == r["date_key"] for r in cd),
         "M06: ngày nhúng trong id_chi_dinh lệch date_key")
    kiem(all(r["id_thu_ngan"][2:10] == r["date_key"] for r in tn),
         "M06: ngày nhúng trong id_thu_ngan lệch date_key")
    kiem(max(r["date_key"] for r in tn) <= ngay_neo_key,
         "M06: có phiếu thu ghi nhận SAU ngày neo (tiền của ngày mai)")
    for ten, rows, khoa in (("fact_chi_dinh_dich_vu", cd, "id_chi_dinh"),
                            ("fact_thu_ngan", tn, "id_thu_ngan"),
                            ("fact_ra_soat_ho_so_bhyt", hs, "ma_ho_so")):
        kiem(len({r[khoa] for r in rows}) == len(rows), f"M06: {ten}.{khoa} bị TRÙNG")
    _kkh = Counter((r["thang_key"], r["ma_phong_ban"]) for r in khdt)
    kiem(all(n == 1 for n in _kkh.values()),
         "M06: khoá ghép fact_ke_hoach_doanh_thu bị TRÙNG (upsert sẽ nuốt dòng)")
    _kdot = Counter((r["luot_dieu_tri_id"], r["hieu_luc_tu"]) for r in dot_scd2)
    kiem(all(n == 1 for n in _kdot.values()),
         "M06: khoá ghép dim_dot_dieu_tri bị TRÙNG")

    # SCD2: mỗi đợt đúng MỘT phiên bản đang hiệu lực, và các phiên bản nối tiếp
    # nhau không hở không chồng. Hai phiên bản cùng `is_current` thì mọi câu "đối
    # tượng hiện hành" nhân đôi dòng — lỗi kinh điển của bảng SCD2.
    ver = defaultdict(list)
    for r in dot_scd2:
        ver[r["luot_dieu_tri_id"]].append(r)
    kiem(all(sum(1 for x in v if x["is_current"] == "true") == 1 for v in ver.values()),
         "M06: có đợt điều trị không đúng MỘT phiên bản is_current")
    kiem(all(all(x["hieu_luc_den"] for x in sorted(v, key=lambda r: r["hieu_luc_tu"])[:-1])
             for v in ver.values()),
         "M06: phiên bản SCD2 không phải cuối cùng mà vẫn để hieu_luc_den rỗng")
    kiem(all(sorted(v, key=lambda r: r["hieu_luc_tu"])[-1]["hieu_luc_den"] == ""
             for v in ver.values()),
         "M06: phiên bản SCD2 hiện hành lại có hieu_luc_den")
    kiem(all(x["hieu_luc_den"] == y["hieu_luc_tu"]
             for v in ver.values()
             for x, y in zip(sorted(v, key=lambda r: r["hieu_luc_tu"]),
                             sorted(v, key=lambda r: r["hieu_luc_tu"])[1:])),
         "M06: hai phiên bản SCD2 kề nhau HỞ hoặc CHỒNG khoảng hiệu lực")

    # Hồ sơ BHYT — accumulating snapshot, ba mốc phải khớp trạng thái. Sai ở đây
    # thì days-in-A/R tính trên tập hồ sơ khác với tập mà denial rate đếm.
    kiem(all(bool(r["so_tien_rui_ro"]) == (r["kq_ra_soat"] != "OK") for r in hs),
         "M06: so_tien_rui_ro không khớp kq_ra_soat (spec: chỉ có giá trị khi <> OK)")
    kiem(all(bool(r["time_gui_ho_so"]) == (r["trang_thai_hien_tai"] != "CHUA_GUI")
             for r in hs),
         "M06: time_gui_ho_so không khớp trạng thái CHƯA GỬI")
    kiem(all(bool(r["time_BHXH_tra_ket_qua"])
             == (tt_hs[r["trang_thai_hien_tai"]]["la_ket_qua_cuoi"] == "true")
             for r in hs),
         "M06: time_BHXH_tra_ket_qua không khớp cờ la_ket_qua_cuoi của trạng thái")
    kiem(all(r["time_BHXH_tra_ket_qua"] > r["time_gui_ho_so"]
             for r in hs if r["time_BHXH_tra_ket_qua"]),
         "M06: có hồ sơ BHXH trả kết quả TRƯỚC khi gửi (days in A/R âm)")
    kiem(all(r["time_doi_soat"] >= r["time_ra_vien"] for r in hs if r["time_ra_vien"]),
         "M06: có hồ sơ đối soát TRƯỚC khi bệnh nhân ra viện")
    kiem(all(abs(float(r["tong_chi"]) - float(r["bhxh_de_nghi_tt"])
                 - float(r["bn_tu_tra"])) < 1 for r in hs),
         "M06: tong_chi ≠ bhxh_de_nghi_tt + bn_tu_tra")

    # ── M09 · Nhân sự & Credentialing ────────────────────────────────────────
    lcc = _rd(D, "dim_loai_chung_chi")
    ttlv = _rd(D, "dim_trang_thai_lam_viec")
    ca_dm = _rd(D, "dim_ca_truc")
    chung_chi = _rd(D, "dim_chung_chi_hanh_nghe")
    kpi = _rd(D, "fact_kpi_van_hanh")
    cme = _rd(D, "fact_cme_tich_luy")
    ca_ng = _rd(D, "fact_ca_truc_khoa_ngay")

    # `nv` / `pb` đã là TẬP MÃ dựng ở đầu main() — dùng lại, không đọc lại file.
    ma_nv, ma_pb = nv, pb
    # A. Toàn vẹn tham chiếu — M09 phải dùng ĐÚNG nhân viên/khoa của bộ seed
    # chung, không tự bịa. Đây là điều kiện để bảng "Giám sát tuân thủ" join được
    # sang khoa thật và để số nhân sự khớp bác sĩ mà M01–M04 gán vào lượt khám.
    kiem({r["ma_loai_chung_chi"] for r in chung_chi} <= {r["ma_loai"] for r in lcc},
         "M09: chứng chỉ trỏ tới loại chứng chỉ không có trong danh mục")
    kiem({r["ma_nhan_vien"] for r in chung_chi} <= ma_nv,
         "M09: chứng chỉ trỏ tới nhân viên không có trong dim_nhan_vien")
    kiem({r["ma_nhan_vien"] for r in kpi} <= ma_nv,
         "M09: fact_kpi_van_hanh trỏ tới nhân viên lạ")
    kiem({r["ma_phong_ban"] for r in kpi if r["ma_phong_ban"]} <= ma_pb,
         "M09: fact_kpi_van_hanh trỏ tới khoa lạ")
    kiem({r["ma_nhan_vien"] for r in cme} <= ma_nv,
         "M09: fact_cme_tich_luy trỏ tới nhân viên lạ")
    kiem({r["id_chung_chi_hanh_nghe"] for r in cme if r["id_chung_chi_hanh_nghe"]}
         <= {r["id_chung_chi"] for r in chung_chi},
         "M09: CME trỏ tới chứng chỉ không tồn tại")
    kiem({r["ma_ca_truc"] for r in ca_ng} <= {r["ma_ca_truc"] for r in ca_dm},
         "M09: lịch trực trỏ tới ca không có trong dim_ca_truc")
    kiem({r["ma_phong_ban"] for r in ca_ng} <= ma_pb,
         "M09: lịch trực trỏ tới khoa lạ")
    kiem({r["ma_trang_thai_hoat_dong"] for r in kpi if r["ma_trang_thai_hoat_dong"]}
         <= {r["ma_trang_thai"] for r in ttlv},
         "M09: KPI trỏ tới trạng thái làm việc lạ")

    # D. Nhất quán nội tại — `so_thieu` là cột DẪN XUẤT mà bên gửi khai tường
    # minh (xem TABLE_SPECS). Khai tường minh chỉ an toàn nếu có chỗ canh: lệch
    # một dòng là thẻ "Thiếu ca trực" đếm một kiểu còn bảng chi tiết cộng kiểu khác.
    lech_ca = [r["id_ca_truc_khoa"] if "id_ca_truc_khoa" in r
               else f"{r['ngay_key']}/{r['ma_phong_ban']}/{r['ma_ca_truc']}"
               for r in ca_ng
               if int(r["so_thieu"]) != int(r["so_dinh_bien"]) - int(r["so_da_phan_cong"])]
    kiem(not lech_ca,
         f"M09: so_thieu ≠ định biên − đã phân công ({len(lech_ca)} dòng)")
    kiem(all(int(r["so_gio_tich_luy"]) >= 0 and int(r["dinh_muc_gio"]) > 0 for r in cme),
         "M09: CME có giờ tích luỹ âm hoặc định mức ≤ 0 (chia cho 0 khi tính %)")
    kiem(all(r["ngay_cap"] < r["ngay_het_han"] for r in chung_chi if r["ngay_het_han"]),
         "M09: có chứng chỉ hết hạn TRƯỚC ngày cấp")

    # C. Độ phủ trạng thái — ba nhánh của quy tắc cảnh báo CCHN (spec: >=90 Còn
    # hạn · 0..89 Sắp hết hạn · <0 Quá hạn) đều phải có dòng. Thiếu một nhánh thì
    # nhánh đó không bao giờ chạy trên dữ liệu thật, và nếu nó sai thì chỉ lộ ra ở
    # môi trường của khách. Cùng lập luận với ba ngưỡng màu của CME.
    con_lai = [(date.fromisoformat(r["ngay_het_han"]) - ANCHOR).days
               for r in chung_chi if r["ngay_het_han"]]
    kiem(any(x < 0 for x in con_lai), "M09: không có chứng chỉ QUÁ HẠN nào để thử nhánh đỏ")
    kiem(any(0 <= x < 90 for x in con_lai),
         "M09: không có chứng chỉ nào rơi vào cửa sổ cảnh báo 90 ngày")
    kiem(any(x >= 90 for x in con_lai), "M09: không có chứng chỉ nào còn hạn xa")
    ty_le_cme = [int(r["so_gio_tich_luy"]) / int(r["dinh_muc_gio"]) * 100 for r in cme]
    kiem(any(x < 50 for x in ty_le_cme) and any(50 <= x < 100 for x in ty_le_cme)
         and any(x >= 100 for x in ty_le_cme),
         "M09: ba ngưỡng màu CME (<50 · 50–99 · =100) không đủ dữ liệu để thử")
    kiem(any(int(r["so_thieu"]) > 0 for r in ca_ng),
         "M09: không ca trực nào thiếu người — thẻ 'Thiếu ca trực' luôn bằng 0")
    kiem(any(r["la_vang_mat"] == "true" for r in ttlv),
         "M09: không trạng thái nào được đánh dấu vắng mặt")

    # ── E. HỢP LÝ NGHIỆP VỤ ──────────────────────────────────────────────────
    # Bốn nhóm trên chỉ hỏi "dữ liệu có TỰ MÂU THUẪN không". Nhóm này hỏi câu khác:
    # dữ liệu KHÔNG mâu thuẫn nhưng có ĐÚNG VỚI ĐỜI THẬT không. Bộ seed trước đó
    # đạt cả 202 bất biến ở trên trong khi vẫn chứa: bé 4 tuổi nằm Nội tổng hợp,
    # cụ ông 72 tuổi khám ở Nhi khoa, bệnh nhân NAM nằm khoa Sản, "mổ lấy thai"
    # cho bé trai 9 tuổi, kíp mổ 7 vai trò mà chỉ 4 người, hai ca mổ chồng giờ
    # trong cùng phòng OR_02, và 320/387 lượt khám do bác sĩ khoa khác khám.
    #
    # Khoá ngoại đều hợp lệ nên không nhóm nào ở trên bắt được — nhưng mở màn hình
    # ra là thấy sai ngay, và một con số sai kiểu đó làm người dùng nghi ngờ luôn
    # cả những con số đúng nằm cạnh nó. Vì vậy đây là nhóm kiểm riêng.
    print("E. HỢP LÝ NGHIỆP VỤ (tuổi · giới · chuyên khoa · lịch mổ)")

    TUOI_NHI, TUOI_SINH_DE = 16, (15, 50)
    KHOA_NHI, KHOA_SAN = "PB003", "PB002"
    bn_ho_so = {r["ma_benh_nhan"]: r for r in T["dim_benh_nhan"]}
    nv_ho_so = {r["ma_nhan_vien"]: r for r in T["dim_nhan_vien"]}

    def _tuoi(ma):
        s = date.fromisoformat(bn_ho_so[ma]["ngay_sinh"])
        return ANCHOR.year - s.year - ((ANCHOR.month, ANCHOR.day) < (s.month, s.day))

    def _san_phu(ma):
        return (bn_ho_so[ma]["gioi_tinh"] == "Nữ"
                and TUOI_SINH_DE[0] <= _tuoi(ma) <= TUOI_SINH_DE[1])

    # E1. Khoa khớp tuổi và giới -----------------------------------------------
    kiem(all(_tuoi(r["ma_benh_nhan"]) < TUOI_NHI for r in dt
             if r["ma_phong_ban"] == KHOA_NHI),
         "E: có bệnh nhân TỪ 16 TUỔI TRỞ LÊN nằm khoa Nhi")
    kiem(all(r["ma_phong_ban"] == KHOA_NHI for r in dt
             if _tuoi(r["ma_benh_nhan"]) < TUOI_NHI),
         "E: có bệnh nhi DƯỚI 16 TUỔI nằm khoa người lớn")
    kiem(all(_san_phu(r["ma_benh_nhan"]) for r in dt if r["ma_phong_ban"] == KHOA_SAN),
         "E: có bệnh nhân KHÔNG PHẢI sản phụ (nam / ngoài tuổi sinh đẻ) nằm khoa Sản")
    kiem(all(_tuoi(r["benh_nhan_ma"]) < TUOI_NHI for r in kcb
             if r["ma_phong_ban"] == KHOA_NHI),
         "E: có người lớn KHÁM ở khoa Nhi")
    # Ca CẤP CỨU không xét: phòng cấp cứu tiếp nhận mọi lứa tuổi, trẻ vào cấp cứu
    # thì khám ở đó rồi mới chuyển khoa Nhi — đó là luồng thật, không phải lỗi.
    kiem(all(r["ma_phong_ban"] == KHOA_NHI for r in kcb
             if _tuoi(r["benh_nhan_ma"]) < TUOI_NHI and r["is_ca_cap_cuu"] != "true"),
         "E: có trẻ dưới 16 tuổi KHÁM ở khoa người lớn")

    # E2. Nhân sự đúng khoa ----------------------------------------------------
    kiem(all(nv_ho_so[r["ma_bac_si_dt"]]["ma_khoa"] == r["ma_phong_ban"] for r in dt),
         "E: bác sĩ điều trị KHÔNG thuộc khoa của đợt nội trú")
    kiem(all(nv_ho_so[r["ma_nhan_vien"]]["ma_khoa"] == r["ma_phong_ban"]
             for r in kcb if r["ma_nhan_vien"]),
         "E: bác sĩ khám KHÔNG thuộc khoa của lượt khám")

    # E3. Ca mổ: dịch vụ hợp chuyên khoa, hợp giới tính -------------------------
    PT_THEO_KHOA = {"PB001": {"DV_PT05", "DV_PT06", "DV_PT08"},
                    "PB002": {"DV_PT03"},
                    "PB003": {"DV_PT05", "DV_PT06"},
                    "PB004": {"DV_PT07", "DV_PT01"},
                    "PB005": {"DV_PT04", "DV_PT02"},
                    "PB007": {"DV_PT01", "DV_PT05", "DV_PT08"}}
    kiem(all(r["ma_dich_vu"] in PT_THEO_KHOA.get(r["ma_phong_ban"], set()) for r in pt),
         "E: ca mổ có dịch vụ KHÔNG thuộc chuyên khoa của khoa mổ")
    kiem(all(_san_phu(r["benh_nhan_ma"]) for r in pt if r["ma_dich_vu"] == "DV_PT03"),
         "E: MỔ LẤY THAI cho bệnh nhân nam hoặc ngoài tuổi sinh đẻ")

    # E4. Kíp mổ và phòng mổ: không ai ở hai chỗ cùng lúc -----------------------
    VAI_KIP = ["bac_si_pt", "phu_mo_1", "phu_mo_2", "bac_si_gay_me",
               "phu_me_1", "phu_me_2", "dieu_duong"]
    kiem(all(len({r[k] for k in VAI_KIP if r[k]}) == len([k for k in VAI_KIP if r[k]])
             for r in pt),
         "E: một người giữ HAI VAI TRÒ trong cùng một kíp mổ")

    def _chong_gio(khoa_lay):
        theo = defaultdict(list)
        for r in pt:
            t1 = datetime.fromisoformat(r["time_bat_dau_phau_thuat"])
            t2 = (datetime.fromisoformat(r["time_ket_thuc_phau_thuat"])
                  if r["time_ket_thuc_phau_thuat"] else t1 + timedelta(
                      minutes=int(float(r["time_tieu_chuan_phau_thuat"]))))
            for ma in khoa_lay(r):
                theo[ma].append((t1, t2, r["ca_phau_thuat_id"]))
        for ma, iv in theo.items():
            iv.sort()
            for a, b_ in zip(iv, iv[1:]):
                if b_[0] < a[1] and a[2] != b_[2]:
                    return False
        return True

    kiem(_chong_gio(lambda r: [r["ma_phong_mo"]]),
         "E: hai ca mổ CHỒNG GIỜ trong cùng một phòng mổ")
    kiem(_chong_gio(lambda r: [r[k] for k in VAI_KIP if r[k]]),
         "E: một người tham gia hai ca mổ CHỒNG GIỜ")

    # E5. Chẩn đoán khớp giới tính và tuổi --------------------------------------
    ICD_SAN_KHOA, ICD_CHI_NU = {"O80", "O82"}, {"O80", "O82", "C50.9"}
    kiem(all(bn_ho_so[r["ma_benh_nhan"]]["gioi_tinh"] == "Nữ" for r in hs
             if r["ma_benh_chinh"] in ICD_CHI_NU),
         "E: chẩn đoán chỉ có ở nữ (sản khoa / u vú) gắn cho bệnh nhân NAM")
    kiem(all(_san_phu(r["ma_benh_nhan"]) for r in hs
             if r["ma_benh_chinh"] in ICD_SAN_KHOA),
         "E: chẩn đoán SẢN KHOA gắn cho bệnh nhân ngoài tuổi sinh đẻ")

    # E6. Mốc kết thúc lượt khám là mốc CUỐI CÙNG ------------------------------
    kiem(all(not (r["time_hoan_thanh"] and r["time_tra_ket_qua_xn"]
                  and r["time_hoan_thanh"] < r["time_tra_ket_qua_xn"]) for r in kcb),
         "E: lượt khám 'hoàn thành' TRƯỚC khi có kết quả xét nghiệm")

    # ── CHỈ GHI NHẬN CÁI ĐÃ XẢY RA (quét TOÀN BỘ thư mục seed) ───────────────
    #
    # Không mốc GHI NHẬN SỰ KIỆN nào được vượt `ANCHOR_NOW` — "bây giờ" của bộ dữ
    # liệu. `seed_build` công bố bất biến này ở quy ước 1b, nhưng trước đây KHÔNG AI
    # KIỂM, nên nó vỡ im lặng và chỉ lộ ra trên dashboard nhiều tuần sau.
    #
    # CHUYỆN ĐÃ XẢY RA (phát hiện 04/08/2026). Ngưỡng TAT nhóm Vi sinh được đặt 2880
    # phút (48 giờ) cho đúng nghiệp vụ nuôi cấy — bản thân con số đó ĐÚNG. Nhưng bộ
    # sinh lấy chính ngưỡng ấy làm biên trên cho TAT ngẫu nhiên, nên mẫu chỉ định
    # buổi sáng ngày neo trả kết quả sang HÔM SAU: 16 ô `t_tra_kq` vượt mốc, 6 ô
    # vượt hẳn sang 28/07. Các dòng đó mang `ma_trang_thai_cls = TT_XN_KQ` kèm giá
    # trị 'Âm tính' và `tat_phut` tính sẵn — dữ liệu tự nhận đã xong trong khi giờ
    # trả kết quả còn cách 29 tiếng. Phễu "Trạng thái mẫu" của M03 vì thế báo 61 mẫu
    # đã trả kết quả trên thực tế 51, ô "Đang thực hiện" báo 3 thay vì 13, và card
    # "TAT Vi sinh TB" báo 11 ca / 1046 phút trong khi chỉ 1 ca thật sự có kết quả.
    #
    # Sửa đúng một chỗ làm vỡ một bất biến ở chỗ khác, mà không có gì nối hai chỗ
    # lại. Phép kiểm này CHÍNH LÀ sợi nối đó — ai đổi ngưỡng lần sau sẽ vỡ ở đây,
    # trước khi nạp, chứ không vỡ trên màn hình điều hành.
    #
    # QUÉT CẢ THƯ MỤC chứ không chỉ các bảng `main()` đã nạp: lỗi thuộc loại "cộng
    # một khoảng thời gian rồi quên kiểm kết quả", mà phép cộng ấy nằm rải khắp bộ
    # sinh — nhánh nào chưa ai nghĩ tới mới đúng là nhánh cần canh.
    #
    # MIỄN TRỪ — cột KẾ HOẠCH / HẠN CHÓT / HIỆU LỰC. Với chúng tương lai KHÔNG phải
    # lỗi mà là bản chất: hạn xử lý sự cố phải nằm ở tương lai thì mới còn hạn.
    COT_KE_HOACH = {"hieu_luc_tu", "hieu_luc_den", "time_deadline_xu_ly", "ngay_het_han"}
    AN_ISO = ANCHOR_NOW.strftime("%Y-%m-%dT%H:%M:%S")
    vuot: dict[str, list[str]] = {}
    for f in sorted(D.glob("*.csv")):
        with f.open(encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                for c, v in r.items():
                    # Chỉ xét ô dạng timestamp đầy đủ. So sánh CHUỖI là đủ: ISO-8601
                    # sắp xếp từ điển trùng với sắp xếp thời gian.
                    if (c not in COT_KE_HOACH and v and len(v) >= 19
                            and v[4] == "-" and v[10] == "T" and v > AN_ISO):
                        vuot.setdefault(f"{f.stem}.{c}", []).append(v)
    kiem(not vuot,
         f"SEED GHI CHUYỆN CHƯA XẢY RA — mốc sự kiện vượt ANCHOR_NOW ({AN_ISO}): "
         + " · ".join(f"{k} ×{len(v)} muộn nhất {max(v)}"
                      for k, v in sorted(vuot.items())))

    # ── HỢP ĐỒNG INGEST: mọi dòng seed phải qua ĐÚNG bộ kiểm mà loader sẽ dùng ──
    #
    # `seed_reset.py` ép từng dòng qua model pydantic trong `INGEST_TABLES` trước khi
    # POST. Nếu một dòng không qua, loader DỪNG GIỮA CHỪNG — silver đã bị xoá xong,
    # còn dữ liệu mới thì nạp dở. Đó là trạng thái tệ nhất có thể, và bộ kiểm phải
    # chặn nó TRƯỚC khi ai đó bấm nạp.
    #
    # CHUYỆN ĐÃ XẢY RA (04/08/2026). Phép kẹp ngày ra viện (quy ước 1b) biến một đợt
    # `RA_VIEN` thành "còn nằm" khi không còn chỗ giữa lúc vào và `ANCHOR_NOW`, nhưng
    # nhánh sinh sự kiện giải phóng giường vẫn chạy và ghi `time_bat_dau_nam` rỗng —
    # mà hợp đồng khai cột đó BẮT BUỘC. 218 bất biến khi ấy vẫn ĐẠT hết: không phép
    # kiểm nào nói về kiểu dữ liệu, nên lỗi chỉ lộ ra ở lần nạp thử.
    #
    # Đọc hợp đồng TỪ CHÍNH `app/modules/ingest/schemas.py`, không chép lại: đó là
    # nguồn sự thật mà loader và bên gửi thật cùng dùng.
    try:
        from app.modules.ingest.schemas import INGEST_TABLES
    except ImportError as e:                       # pydantic thiếu / chạy ngoài venv
        INGEST_TABLES = {}
        kiem(False, f"không import được hợp đồng ingest để kiểm seed: {e}")
    loi_hd: list[str] = []
    for ten_bang, model in INGEST_TABLES.items():
        f = D / f"{ten_bang}.csv"
        if not f.exists():
            continue
        with f.open(encoding="utf-8") as fh:
            for i, r in enumerate(csv.DictReader(fh), start=2):   # 2 = sau dòng header
                try:
                    # Ô TRỐNG = NULL, đúng quy ước 2 của bộ sinh và đúng cách loader làm.
                    model(**{k: (v if v != "" else None) for k, v in r.items()})
                except Exception as e:
                    loi_hd.append(f"{ten_bang}.csv dòng {i}: "
                                  f"{str(e).splitlines()[1] if len(str(e).splitlines()) > 1 else e}")
                    break        # một lỗi mỗi bảng là đủ để biết bảng đó hỏng
    kiem(not loi_hd, "SEED KHÔNG QUA HỢP ĐỒNG INGEST — loader sẽ dừng giữa chừng: "
                     + " · ".join(loi_hd[:6]))

    # ── Kết luận ─────────────────────────────────────────────────────────────
    print()
    if LOI:
        for x in LOI:
            print(f"  ✗ {x}")
        print(f"\n{len(LOI)} BẤT BIẾN VỠ / {DAT + len(LOI)} kiểm.")
        return 1
    print(f"TẤT CẢ BẤT BIẾN ĐỀU ĐẠT ({DAT} kiểm).")
    print(f"  fact_phau_thuat PHẲNG: {len(pt_phang)} dòng / {len(pt)} ca mổ")
    print(f"  bệnh nhân {len(bn)} · lượt khám {len(kcb)} · nội trú {len(dt)} · "
          f"XN {len(xn)} · CĐHA {len(ha)} · ca mổ {len(pt)} · "
          f"vật tư {len(vt)} · mã kho {len(dtv)} · dòng tồn {len(tk)}")
    print(f"  M10: {len(tc)} tiêu chí × {len(quy_ds)} kỳ = {len(dg83)} dòng chấm · "
          f"KSNK {len(gs)} dòng / {len(ct_ksnk)} chỉ tiêu · "
          f"sự cố {len(sc)} ({len(sc_moi)} trong tháng {thang_sc})")
    dt_neo = sum(float(r["thanh_tien"]) for r in dt_hom_nay)
    print(f"  M06: chỉ định {len(cd)} · phiếu thu {len(tn)} "
          f"(doanh thu ngày neo {dt_neo:,.0f}đ / {len(dt_hom_nay)} dòng) · "
          f"hồ sơ BHYT {len(hs)} ({len(co_kq)} đã có kết quả) · kế hoạch {len(khdt)} dòng")
    print(f"  M09: {len(chung_chi)} chứng chỉ / {len(lcc)} loại "
          f"(quá hạn {sum(1 for x in con_lai if x < 0)} · "
          f"sắp hết hạn {sum(1 for x in con_lai if 0 <= x < 90)} · "
          f"còn hạn {sum(1 for x in con_lai if x >= 90)}) · "
          f"KPI {len(kpi)} dòng · CME {len(cme)} · "
          f"lịch trực {len(ca_ng)} ({sum(1 for r in ca_ng if int(r['so_thieu']) > 0)} ca thiếu người)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
