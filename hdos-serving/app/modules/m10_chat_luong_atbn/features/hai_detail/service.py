"""Business logic /hai/detail — bảng giám sát nhiễm khuẩn theo khoa, phân trang.

Cột theo spec: mã phòng ban · mã chỉ tiêu · tên chỉ tiêu · số ca nhiễm khuẩn ·
số ngày nguy cơ cộng dồn · điểm đánh giá · điểm tối đa.

`ty_le` của TỪNG DÒNG vẫn được tính lại từ tử/mẫu × hệ số, dù ở grain này cột bên
gửi đúng ra phải khớp: một chỗ tính, một quy tắc. Chênh lệch giữa số ta tính và số
bên gửi được trả kèm (`ty_le_ben_gui`) để đối chiếu — lệch nhau là dấu hiệu bên
gửi hiểu khác định nghĩa mẫu số, và thà thấy sớm.
"""

from app.shared import gold
from app.shared.song_song import nap_truoc

from ...common.repository import DIEM_TOI_DA_KSNK, KY_THANG
from .repository import HaiDetailRepository

TRANG_MAC_DINH = 20
TRANG_TRAN = 100

CHUA_DOC_DUOC = "chưa đọc được kho dữ liệu"


class HaiDetailService:
    def __init__(self, repo: HaiDetailRepository):
        self.repo = repo

    def detail(self, ma_ky=None, ma_phong_ban=None, ma_chi_tieu=None,
               limit=None, offset=None) -> dict:
        ky = self._ky(ma_ky)
        khoa = gold.safe_str(ma_phong_ban) if ma_phong_ban else None
        ct = gold.safe_str(ma_chi_tieu).upper() if ma_chi_tieu else None
        n = gold.safe_limit(limit, default=TRANG_MAC_DINH, maximum=TRANG_TRAN)
        off = max(0, int(offset or 0))

        # 3 truy vấn độc lập, tham số đã chốt xong ở trên → nạp trước song song.
        nap_truoc(
            lambda: self.repo.danh_sach(ky, khoa, ct, n, off),
            lambda: self.repo.dem(ky, khoa, ct),
            lambda: self.repo.ky_hien_hanh("fact_giam_sat_nhiem_khuan", KY_THANG),
        )

        rows = self.repo.danh_sach(ky, khoa, ct, n, off)
        dem = self.repo.dem(ky, khoa, ct)
        hien = self.repo.ky_hien_hanh("fact_giam_sat_nhiem_khuan", KY_THANG)
        ten_ky = (rows[0].get("ten_ky") if rows else None) or (hien or {}).get("ten_ky")

        mau = (dem or {}).get("mau_so") or 0
        return {
            "items": [self._row(r) for r in rows] if rows else [],
            "total": (dem or {}).get("tong") or 0,
            "limit": n,
            "offset": off,
            "ma_ky": ky or (hien or {}).get("ma_ky"),
            "ky_label": ten_ky if rows is not None else CHUA_DOC_DUOC,
            "ma_phong_ban": khoa,
            "ma_chi_tieu": ct,
            "tu_so": (dem or {}).get("tu_so") or 0,
            "mau_so": mau,
            "diem_toi_da": DIEM_TOI_DA_KSNK,
        }

    def _ky(self, ma_ky) -> str | None:
        if not ma_ky:
            return None
        an_toan = gold.safe_str(ma_ky)
        return an_toan if self.repo.ky_hop_le(an_toan) else None

    @staticmethod
    def _row(r: dict) -> dict:
        mau = r.get("mau_so") or 0
        he_so = r.get("he_so_quy_doi") or 1
        ty_le = round(r["tu_so"] / mau * he_so, 3) if mau and r.get("tu_so") is not None else None
        nguong = r.get("nguong")
        dat = None
        if ty_le is not None and nguong is not None:
            dat = ty_le <= nguong if r.get("chieu_tot") != "CAO_TOT" else ty_le >= nguong
        diem = r.get("diem")
        gui = r.get("ty_le_ben_gui")
        return {
            "ma_phong_ban": r.get("ma_phong_ban"),
            "ten_phong_ban": r.get("ten_phong_ban"),
            "ma_chi_tieu": r["ma_chi_tieu"],
            "ten_chi_tieu": r.get("ten_chi_tieu"),
            "nhom_chi_tieu": r.get("nhom_chi_tieu"),
            "ten_tu_so": r.get("ten_tu_so"),
            "ten_mau_so": r.get("ten_mau_so"),
            "tu_so": r.get("tu_so") or 0,
            "mau_so": mau,
            "he_so_quy_doi": r.get("he_so_quy_doi"),
            "ty_le": ty_le,
            "ty_le_ben_gui": round(float(gui), 3) if gui is not None else None,
            "nguong": float(nguong) if nguong is not None else None,
            "chieu_tot": r.get("chieu_tot"),
            "dat_nguong": dat,
            "don_vi_tinh": r.get("don_vi_tinh"),
            "diem": round(float(diem), 2) if diem is not None else None,
            "diem_toi_da": DIEM_TOI_DA_KSNK,
            "ghi_chu": r.get("ghi_chu") or None,
        }
