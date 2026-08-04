#!/usr/bin/env python3
"""BẤT BIẾN LIÊN THÔNG CỦA DỮ LIỆU SIMULATOR — chạy SAU KHI bơm.

    python tools/sim_check.py                      # đọc dữ liệu thật qua Trino
    python tools/sim_check.py --jsonl /tmp/sim_out # đọc dump ngoại tuyến (chạy thử)

Vì sao cần một bộ kiểm RIÊNG bên cạnh `seed_check.py`: `seed_check` kiểm bộ seed
TRƯỚC KHI NẠP, trên các file CSV tĩnh. Còn dữ liệu simulator chỉ tồn tại SAU KHI đã
bơm vào kho, và cái đáng ngờ ở nó không phải từng bảng đúng hay sai — mà là các
bảng có NÓI CÙNG MỘT CÂU CHUYỆN hay không.

Đó đúng là chỗ bản simulator trước hỏng, và hỏng im lặng: mọi bảng đều hợp lệ,
mọi con số đều cộng khớp, chỉ có điều bệnh nhân nhập viện chưa từng được khám, ca
mổ thuộc về người không có giường, và phiếu thu ứng với dịch vụ không ai thực hiện.
Không câu SQL nào báo lỗi. Chỉ một bộ kiểm CHÉO MODULE mới bắt được.

CHỈ KIỂM DỮ LIỆU CỦA SIMULATOR (tiền tố SIM-/CDSIM/TNSIM/RSSIM/PTSIM, khoá >= dải
riêng). Bộ seed có những dòng dở dang là chủ ý của nó, không phải rác.

PASS = in "TẤT CẢ BẤT BIẾN LIÊN THÔNG ĐỀU ĐẠT" và thoát 0.
"""

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from simulator import ID_MIN  # noqa: E402  (dải khoá riêng — nguồn sự thật duy nhất)
# Luật nghiệp vụ (khoa theo tuổi/giới, dịch vụ mổ theo khoa) khai MỘT CHỖ ở
# `seed_build` — bộ sinh, bộ bơm và hai bộ kiểm đều đọc từ đó, nên không có đường
# nào để một bên nới luật mà bên kia vẫn báo xanh.
from seed_build import (  # noqa: E402
    ICD_CHI_NU,
    PT_THEO_KHOA,
    la_san_phu as _san_phu,
    la_tre_em as _tre_em,
)


def _rows_csv(ten: str) -> list[dict]:
    """Đọc danh mục từ `seed/*.csv` — dim không đổi sau khi bơm nên đọc thẳng file
    nhanh hơn và không phải mở thêm kết nối Trino chỉ để tra tuổi bệnh nhân."""
    import csv
    p = Path(__file__).resolve().parents[1] / "seed" / f"{ten}.csv"
    with p.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))

LOI: list[str] = []
DAT = 0


def kiem(dieu_kien: bool, mo_ta: str) -> None:
    global DAT
    if dieu_kien:
        DAT += 1
    else:
        LOI.append(mo_ta)


# ── Nguồn dữ liệu ─────────────────────────────────────────────────────────────
# Hai nguồn, CÙNG MỘT bộ bất biến chạy trên cả hai. Nhờ vậy sửa simulator xong là
# kiểm được ngay bằng dump ngoại tuyến, không phải dựng cả Trino/MinIO chỉ để biết
# một mối nối có đứt hay không.
BANG = ["fact_kham_chua_benh", "fact_dieu_tri", "fact_giuong_thay_doi",
        "fact_ket_qua_xn", "fact_cdha", "fact_phau_thuat", "fact_vat_tu_phau_thuat",
        "fact_chi_dinh_dich_vu", "fact_thu_ngan", "fact_ra_soat_ho_so_bhyt",
        "fact_su_co_y_khoa"]

# PK của từng bảng — cần để GỘP CÁC PHIÊN BẢN. Ingest upsert theo PK, nên một dòng
# được POST nhiều lần khi nó tiến qua các bước; đọc dump mà không gộp thì thấy cùng
# một lượt khám ở cả 5 trạng thái và mọi bất biến trạng thái đều "vỡ".
PK = {
    "fact_kham_chua_benh": ("so_kham_benh_id",),
    "fact_dieu_tri": ("luot_dieu_tri_id",),
    "fact_giuong_thay_doi": ("thay_doi_giuong_id",),
    "fact_ket_qua_xn": ("id_kq_xn",),
    "fact_cdha": ("id_cdha",),
    "fact_phau_thuat": ("ca_phau_thuat_id", "ma_vtth_phong_mo"),
    "fact_vat_tu_phau_thuat": ("vat_tu_ca_mo_id",),
    "fact_chi_dinh_dich_vu": ("id_chi_dinh",),
    "fact_thu_ngan": ("id_thu_ngan",),
    "fact_ra_soat_ho_so_bhyt": ("ma_ho_so",),
    "fact_su_co_y_khoa": ("id_su_co",),
}

# Điều kiện lọc RIÊNG dòng của simulator — giống hệt `simulator._cleanup()`.
LOC_SQL = {
    "fact_kham_chua_benh": "so_kham_benh_id LIKE 'SIM-%'",
    "fact_dieu_tri": f"luot_dieu_tri_id >= {ID_MIN}",
    "fact_giuong_thay_doi": f"thay_doi_giuong_id >= {ID_MIN}",
    "fact_ket_qua_xn": f"id_kq_xn >= {ID_MIN}",
    "fact_cdha": f"id_cdha >= {ID_MIN}",
    "fact_phau_thuat": "ca_phau_thuat_id LIKE 'PTSIM%'",
    "fact_vat_tu_phau_thuat": "ca_phau_thuat_id LIKE 'PTSIM%'",
    "fact_chi_dinh_dich_vu": "id_chi_dinh LIKE 'CDSIM%'",
    "fact_thu_ngan": "id_thu_ngan LIKE 'TNSIM%'",
    "fact_ra_soat_ho_so_bhyt": "ma_ho_so LIKE 'RSSIM%'",
    "fact_su_co_y_khoa": "id_su_co LIKE 'SCSIM%'",
}


def _la_sim(t: str, r: dict) -> bool:
    def _id(c):
        return r.get(c) or ""
    if t == "fact_kham_chua_benh":
        return str(_id("so_kham_benh_id")).startswith("SIM-")
    if t in ("fact_dieu_tri", "fact_giuong_thay_doi", "fact_ket_qua_xn", "fact_cdha"):
        col = PK[t][0]
        try:
            return int(r[col]) >= ID_MIN
        except (TypeError, ValueError, KeyError):
            return False
    if t in ("fact_phau_thuat", "fact_vat_tu_phau_thuat"):
        return str(_id("ca_phau_thuat_id")).startswith("PTSIM")
    return str(_id(PK[t][0])).startswith(("CDSIM", "TNSIM", "RSSIM", "SCSIM"))


def doc_jsonl(d: Path) -> dict[str, list[dict]]:
    out = {}
    for t in BANG:
        f = d / f"{t}.jsonl"
        if not f.exists():
            out[t] = []
            continue
        # GỘP THEO PK, giữ bản GHI SAU CÙNG — đúng ngữ nghĩa upsert của ingest.
        gop: dict[tuple, dict] = {}
        for line in f.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            gop[tuple(str(r.get(c)) for c in PK[t])] = r
        out[t] = [r for r in gop.values() if _la_sim(t, r)]
    return out


def doc_trino(schema: str) -> dict[str, list[dict]]:
    import trino
    cur = trino.dbapi.connect(
        host=os.environ.get("SIM_TRINO_HOST", "localhost"),
        port=int(os.environ.get("SIM_TRINO_PORT", "8080")),
        user=os.environ.get("SIM_TRINO_USER", "hdos"),
    ).cursor()
    out = {}
    for t in BANG:
        try:
            cur.execute(f"SELECT * FROM {schema}.{t} WHERE {LOC_SQL[t]}")
            cols = [c[0] for c in cur.description]
            out[t] = [dict(zip(cols, r)) for r in cur.fetchall()]
        except Exception as e:  # noqa: BLE001 — bảng chưa có thì coi như rỗng
            print(f"  [!] không đọc được {t}: {e}")
            out[t] = []
    return out


def _b(v) -> bool:
    """Boolean từ cả hai nguồn: Trino trả bool, JSONL/CSV có thể là chuỗi."""
    return v is True or str(v).lower() == "true"


def _f(v) -> float:
    return 0.0 if v in (None, "") else float(v)


def _dt(v):
    if v in (None, ""):
        return None
    return v if isinstance(v, datetime) else datetime.fromisoformat(str(v))


# ── BẤT BIẾN ──────────────────────────────────────────────────────────────────
def kiem_lien_thong(T: dict[str, list[dict]]) -> None:
    kcb = T["fact_kham_chua_benh"]
    dtr = T["fact_dieu_tri"]
    gt = T["fact_giuong_thay_doi"]
    xn = T["fact_ket_qua_xn"]
    pt = T["fact_phau_thuat"]
    vt = T["fact_vat_tu_phau_thuat"]
    cd = T["fact_chi_dinh_dich_vu"]
    tn = T["fact_thu_ngan"]
    hs = T["fact_ra_soat_ho_so_bhyt"]

    kcb_theo_id = {r["so_kham_benh_id"]: r for r in kcb}
    dt_theo_id = {str(r["luot_dieu_tri_id"]): r for r in dtr}

    # ── A. MỘT NGƯỜI MỘT CHỖ ─────────────────────────────────────────────────
    mo = [r for r in dtr if not r.get("time_ra_vien")]
    trung = [bn for bn in {r["ma_benh_nhan"] for r in mo}
             if sum(1 for r in mo if r["ma_benh_nhan"] == bn) > 1]
    kiem(not trung,
         f"A1. {len(trung)} bệnh nhân có >1 đợt nội trú đang mở cùng lúc: {trung[:5]}")

    kham_do = {r["benh_nhan_ma"] for r in kcb if str(r.get("trang_thai_kham_id")) != "3"}
    nam_vien = {r["ma_benh_nhan"] for r in mo}
    ca_hai = kham_do & nam_vien
    kiem(not ca_hai,
         f"A2. {len(ca_hai)} bệnh nhân vừa đang chờ/đang khám ngoại trú vừa nằm nội "
         f"trú: {sorted(ca_hai)[:5]}")

    giuong_mo = [r for r in gt if not r.get("time_ket_thuc_nam")]
    g_trung = [g for g in {r["ma_giuong_benh"] for r in giuong_mo}
               if sum(1 for r in giuong_mo if r["ma_giuong_benh"] == g) > 1]
    kiem(not g_trung, f"A3. {len(g_trung)} giường có >1 người đang nằm: {g_trung[:5]}")

    # ── B. NHÂN QUẢ GIỮA CÁC MODULE ──────────────────────────────────────────
    # Mỗi đợt nội trú phải truy được về một lượt khám đã CHỐT nhập viện.
    thieu_kb = []
    for r in dtr:
        ev = next((e for e in gt
                   if str(e["luot_dieu_tri_id"]) == str(r["luot_dieu_tri_id"])
                   and str(e.get("loai_su_kien_giuong_id")) == "1"), None)
        ly_do = (ev or {}).get("reason") or ""
        ma_kb = ly_do.replace("Nhập viện từ lượt khám ", "").strip()
        kb = kcb_theo_id.get(ma_kb)
        if kb is None or not _b(kb.get("trang_thai_nhap_vien")):
            thieu_kb.append(r["luot_dieu_tri_id"])
    kiem(not thieu_kb,
         f"B1. {len(thieu_kb)} đợt nội trú KHÔNG truy được về lượt khám chốt nhập "
         f"viện: {thieu_kb[:5]}")

    # Lượt khám đã chỉ định CLS thì phải có phiếu XN của chính bệnh nhân đó.
    co_xn = {r["ma_benh_nhan"] for r in xn}
    thieu_xn = [r["so_kham_benh_id"] for r in kcb
                if r.get("time_chi_dinh_cls") and r["benh_nhan_ma"] not in co_xn]
    kiem(not thieu_xn,
         f"B2. {len(thieu_xn)} lượt khám có time_chi_dinh_cls nhưng KHÔNG có dòng "
         f"fact_ket_qua_xn nào: {thieu_xn[:5]}")

    # Trạng thái XN trên lượt khám phải khớp mốc thời gian của chính nó.
    lech = [r["so_kham_benh_id"] for r in kcb
            if str(r.get("trang_thai_xn_id")) == "4" and not r.get("time_tra_ket_qua_xn")]
    kiem(not lech,
         f"B3. {len(lech)} lượt khai 'Đã trả kết quả' mà time_tra_ket_qua_xn NULL: "
         f"{lech[:5]}")
    lech2 = [r["so_kham_benh_id"] for r in kcb
             if r.get("time_chi_dinh_cls") and str(r.get("trang_thai_xn_id")) == "6"]
    kiem(not lech2,
         f"B4. {len(lech2)} lượt đã chỉ định CLS mà trạng thái XN vẫn là 'Không có "
         f"XN': {lech2[:5]}")

    # Ca mổ phải thuộc một bệnh nhân có đợt nội trú BAO TRÙM thời gian mổ.
    ca = {r["ca_phau_thuat_id"]: r for r in pt}
    mo_lac = []
    for cid, r in ca.items():
        bd = _dt(r.get("time_bat_dau_phau_thuat"))
        hop = [d for d in dtr if d["ma_benh_nhan"] == r["benh_nhan_ma"]
               and _dt(d.get("time_nhap_vien_dt")) and _dt(d["time_nhap_vien_dt"]) <= bd
               and (not d.get("time_ra_vien") or _dt(d["time_ra_vien"]) >= bd)]
        if not hop:
            mo_lac.append(cid)
    kiem(not mo_lac,
         f"B5. {len(mo_lac)} ca mổ của bệnh nhân KHÔNG có đợt nội trú bao trùm giờ "
         f"mổ: {mo_lac[:5]}")

    # Khoa trên ca mổ phải là khoa của MỘT ĐỢT CHIẾM GIƯỜNG có thật của bệnh nhân đó.
    # Đối chiếu với sự kiện giường chứ không với `fact_dieu_tri`: đổi giường làm khoa
    # trên lượt điều trị thay đổi, nên khoa lúc mổ có thể khác khoa lúc ra viện —
    # so với dòng cuối cùng sẽ báo sai cho một ca hoàn toàn hợp lệ.
    khoa_cua_bn: dict[str, set] = {}
    for e in gt:
        khoa_cua_bn.setdefault(e["ma_benh_nhan"], set()).add(e["ma_phong_ban"])
    khoa_lech = [cid for cid, r in ca.items()
                 if r["ma_phong_ban"] not in khoa_cua_bn.get(r["benh_nhan_ma"], set())]
    kiem(not khoa_lech,
         f"B6. {len(khoa_lech)} ca mổ ghi khoa mà bệnh nhân chưa từng nằm: {khoa_lech[:5]}")

    # ── C. TIỀN: CHỈ ĐỊNH ↔ PHIẾU THU ────────────────────────────────────────
    cd_key = {}
    for r in cd:
        cd_key.setdefault((r["ma_benh_nhan"], r["ma_dich_vu"]), []).append(r)
    mo_coi = [r["id_thu_ngan"] for r in tn
              if _b(r.get("la_doanh_thu")) and r.get("ma_dich_vu")
              and (r["ma_benh_nhan"], r["ma_dich_vu"]) not in cd_key]
    kiem(not mo_coi,
         f"C1. {len(mo_coi)} dòng thu DOANH THU không có chỉ định dịch vụ tương ứng "
         f"(tiền thu cho việc không ai làm): {mo_coi[:5]}")

    # Ba bất biến tiền của một dòng thu.
    #
    # BA vế, không phải hai: `bh_tu_tra` là phần BẢO HIỂM TƯ NHÂN chi trả — quỹ
    # khác hẳn quỹ BHYT, và đối tượng 4 (BH tư nhân) có cột đó khác 0. Bỏ nó ra
    # ngoài thì mọi dòng thu của đối tượng 4 đều "vỡ" trong khi bản thân dòng đó
    # cộng đúng; bất biến sai làm người đọc đi sửa dữ liệu đang đúng.
    vo_tien = [r["id_thu_ngan"] for r in tn
               if abs(_f(r["thanh_tien"]) - _f(r["bhyt_tra"]) - _f(r.get("bh_tu_tra"))
                      - _f(r["bn_tra"])) > 1]
    kiem(not vo_tien,
         f"C2. {len(vo_tien)} dòng thu vỡ 'thanh_tien = bhyt_tra + bh_tu_tra + "
         f"bn_tra': {vo_tien[:5]}")
    vo_bn = [r["id_thu_ngan"] for r in tn
             if abs(_f(r["bn_tra"]) - _f(r["bncct"]) - _f(r["bntt"])) > 1]
    kiem(not vo_bn,
         f"C3. {len(vo_bn)} dòng thu vỡ 'bn_tra = bncct + bntt': {vo_bn[:5]}")
    sai_co = [r["id_thu_ngan"] for r in tn
              if _b(r.get("la_doanh_thu")) != (r.get("loai_phieu") == "Thu tiền")]
    kiem(not sai_co,
         f"C4. {len(sai_co)} dòng có la_doanh_thu không khớp loai_phieu: {sai_co[:5]}")

    # thanh_tien của chỉ định = đơn giá × số lượng.
    vo_cd = [r["id_chi_dinh"] for r in cd
             if abs(_f(r["thanh_tien"]) - _f(r["don_gia"]) * _f(r["so_luong"])) > 1]
    kiem(not vo_cd,
         f"C5. {len(vo_cd)} dòng chỉ định vỡ 'thanh_tien = don_gia × so_luong': {vo_cd[:5]}")

    # Đối tượng thanh toán CỐ ĐỊNH theo bệnh nhân trên cả hai bảng tiền.
    dt_cua = {}
    xung_dot = set()
    for r in cd + tn:
        bn, k = r["ma_benh_nhan"], r.get("doi_tuong_key")
        if k in (None, ""):
            continue
        if dt_cua.setdefault(bn, k) != k:
            xung_dot.add(bn)
    kiem(not xung_dot,
         f"C6. {len(xung_dot)} bệnh nhân mang NHIỀU đối tượng thanh toán khác nhau: "
         f"{sorted(xung_dot)[:5]}")

    # Đợt nội trú CÒN NẰM không được có doanh thu (viện phí ghi nhận lúc quyết toán).
    con_nam = {str(r["luot_dieu_tri_id"]) for r in mo}
    som = [r["id_thu_ngan"] for r in tn
           if _b(r.get("la_doanh_thu")) and str(r.get("luot_dieu_tri_id")) in con_nam]
    kiem(not som,
         f"C7. {len(som)} dòng doanh thu của đợt CÒN NẰM (phải chờ quyết toán ra "
         f"viện): {som[:5]}")

    # ── D. HỒ SƠ BHYT ────────────────────────────────────────────────────────
    lac = [r["ma_ho_so"] for r in hs if str(r.get("luot_dieu_tri_id")) not in dt_theo_id]
    kiem(not lac,
         f"D1. {len(lac)} hồ sơ BHYT không trỏ tới đợt điều trị nào có thật: {lac[:5]}")

    moc_lech = []
    for r in hs:
        d = dt_theo_id.get(str(r.get("luot_dieu_tri_id")))
        if d and (_dt(r.get("time_vao_vien")) != _dt(d.get("time_nhap_vien_dt"))
                  or _dt(r.get("time_ra_vien")) != _dt(d.get("time_ra_vien"))):
            moc_lech.append(r["ma_ho_so"])
    kiem(not moc_lech,
         f"D2. {len(moc_lech)} hồ sơ có mốc vào/ra viện KHÁC đợt điều trị của nó: "
         f"{moc_lech[:5]}")

    vo_hs = [r["ma_ho_so"] for r in hs
             if abs(_f(r["tong_chi"]) - _f(r["bhxh_de_nghi_tt"]) - _f(r["bn_tu_tra"])) > 1]
    kiem(not vo_hs,
         f"D3. {len(vo_hs)} hồ sơ vỡ 'tong_chi = bhxh_de_nghi_tt + bn_tu_tra': {vo_hs[:5]}")

    rui_ro_sai = [r["ma_ho_so"] for r in hs
                  if (r.get("kq_ra_soat") == "OK") != (r.get("so_tien_rui_ro") in (None, ""))]
    kiem(not rui_ro_sai,
         f"D4. {len(rui_ro_sai)} hồ sơ có so_tien_rui_ro không khớp kq_ra_soat (bẫy "
         f"#7 của M06): {rui_ro_sai[:5]}")

    chua_gui_sai = [r["ma_ho_so"] for r in hs
                    if r.get("trang_thai_hien_tai") == "CHUA_GUI" and r.get("time_gui_ho_so")]
    kiem(not chua_gui_sai,
         f"D5. {len(chua_gui_sai)} hồ sơ CHƯA GỬI mà đã có time_gui_ho_so: {chua_gui_sai[:5]}")

    # ── E. VẬT TƯ CA MỔ ──────────────────────────────────────────────────────
    cd_ma = {(r["ma_benh_nhan"], r["ma_dich_vu"]) for r in cd}
    vt_thieu = [v["vat_tu_ca_mo_id"] for v in vt
                if v["ca_phau_thuat_id"] in ca
                and (ca[v["ca_phau_thuat_id"]]["benh_nhan_ma"], v["ma_vat_tu"]) not in cd_ma
                and ca[v["ca_phau_thuat_id"]].get("time_ket_thuc_phau_thuat")]
    kiem(not vt_thieu,
         f"E1. {len(vt_thieu)} dòng vật tư của ca mổ ĐÃ XONG mà không có chỉ định "
         f"tính tiền: {vt_thieu[:5]}")

    # ── F. HỢP LÝ NGHIỆP VỤ (tuổi · giới · chuyên khoa) ───────────────────────
    # Các nhóm trên hỏi "các bảng có nói cùng một câu chuyện không". Nhóm này hỏi
    # câu còn lại: câu chuyện đó có XẢY RA ĐƯỢC ngoài đời không. Dữ liệu bơm thêm
    # từng dựng ra bé 4 tuổi nằm Nội tổng hợp và "mổ lấy thai" cho bệnh nhân nam —
    # liên thông hoàn hảo, khoá ngoại hợp lệ, và sai ngay từ cái nhìn đầu tiên.
    ho_so = {r["ma_benh_nhan"]: r for r in _rows_csv("dim_benh_nhan")}
    nv_khoa = {r["ma_nhan_vien"]: r["ma_khoa"] for r in _rows_csv("dim_nhan_vien")}

    lech_khoa = [r["luot_dieu_tri_id"] for r in dtr
                 if nv_khoa.get(r["ma_bac_si_dt"]) not in (None, r["ma_phong_ban"])]
    kiem(not lech_khoa,
         f"F1. {len(lech_khoa)} đợt nội trú do bác sĩ KHOA KHÁC phụ trách: {lech_khoa[:5]}")

    sai_tuoi = [r["luot_dieu_tri_id"] for r in dtr
                if r["ma_benh_nhan"] in ho_so
                and (_tre_em(ho_so[r["ma_benh_nhan"]]) != (r["ma_phong_ban"] == "PB003"))]
    kiem(not sai_tuoi,
         f"F2. {len(sai_tuoi)} đợt nội trú xếp SAI khoa theo tuổi (trẻ <16 phải ở "
         f"khoa Nhi, người lớn không được ở khoa Nhi): {sai_tuoi[:5]}")

    sai_san = [r["luot_dieu_tri_id"] for r in dtr
               if r["ma_phong_ban"] == "PB002" and r["ma_benh_nhan"] in ho_so
               and not _san_phu(ho_so[r["ma_benh_nhan"]])]
    kiem(not sai_san,
         f"F3. {len(sai_san)} đợt nội trú ở khoa Sản mà bệnh nhân KHÔNG phải sản "
         f"phụ: {sai_san[:5]}")

    sai_mo = [c["ca_phau_thuat_id"] for c in ca.values()
              if c["ma_dich_vu"] not in PT_THEO_KHOA.get(c["ma_phong_ban"], set())]
    kiem(not sai_mo,
         f"F4. {len(sai_mo)} ca mổ có dịch vụ KHÔNG thuộc chuyên khoa của khoa mổ: "
         f"{sai_mo[:5]}")

    sai_thai = [c["ca_phau_thuat_id"] for c in ca.values()
                if c["ma_dich_vu"] == "DV_PT03" and c["benh_nhan_ma"] in ho_so
                and not _san_phu(ho_so[c["benh_nhan_ma"]])]
    kiem(not sai_thai,
         f"F5. {len(sai_thai)} ca MỔ LẤY THAI cho bệnh nhân nam / ngoài tuổi sinh "
         f"đẻ: {sai_thai[:5]}")

    sai_icd = [r["ma_ho_so"] for r in hs
               if r.get("ma_benh_chinh") in ICD_CHI_NU and r["ma_benh_nhan"] in ho_so
               and ho_so[r["ma_benh_nhan"]]["gioi_tinh"] != "Nữ"]
    kiem(not sai_icd,
         f"F6. {len(sai_icd)} hồ sơ BHYT gắn chẩn đoán CHỈ CÓ Ở NỮ cho bệnh nhân "
         f"nam: {sai_icd[:5]}")

    return {
        "kcb": len(kcb), "dtr": len(dtr), "mo": len(mo), "xn": len(xn),
        "pt": len(ca), "cd": len(cd), "tn": len(tn), "hs": len(hs),
        "doanh_thu": sum(_f(r["thanh_tien"]) for r in tn if _b(r.get("la_doanh_thu"))),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--jsonl", metavar="DIR",
                    help="đọc dump JSONL thay vì Trino (dùng khi chạy thử ngoại tuyến)")
    ap.add_argument("--schema", default=os.environ.get(
        "SIM_SILVER_SCHEMA", os.environ.get("HDOS_SILVER_SCHEMA", "hdos_silver.hdos_silver")))
    a = ap.parse_args()

    T = doc_jsonl(Path(a.jsonl)) if a.jsonl else doc_trino(a.schema)
    if not any(T.values()):
        print("Không có dòng nào của simulator để kiểm. Chạy simulator trước.")
        return 1
    tk = kiem_lien_thong(T)

    print()
    if LOI:
        for x in LOI:
            print(f"  ✗ {x}")
        print(f"\n{len(LOI)} BẤT BIẾN VỠ / {DAT + len(LOI)} kiểm.")
        return 1
    print(f"TẤT CẢ BẤT BIẾN LIÊN THÔNG ĐỀU ĐẠT ({DAT} kiểm).")
    print(f"  lượt khám {tk['kcb']} · nội trú {tk['dtr']} (đang nằm {tk['mo']}) · "
          f"XN {tk['xn']} · ca mổ {tk['pt']}")
    print(f"  M06: chỉ định {tk['cd']} · phiếu thu {tk['tn']} · hồ sơ BHYT {tk['hs']} · "
          f"doanh thu {tk['doanh_thu']:,.0f}đ")
    return 0


if __name__ == "__main__":
    sys.exit(main())
