"""Business logic /cme/progress — bảng tiến độ đào tạo liên tục (CME).

Bốn cột theo spec: Nhân viên · CME Hiện tại · Trạng thái · GAP Analysis.

⚠️ SPEC MÔ TẢ BA CHU KỲ KHÁC NHAU CHO CÙNG MỘT CHỈ SỐ, và đây là chỗ phải nói ra
thay vì lặng lẽ chọn một:

    bảng Tổng quan   → "CME (giờ/60)"                     → 60 giờ
    phần fact        → "48 giờ / 2 năm, TT 22/2013/TT-BYT" → 48 giờ / 2 năm
    tab CME progress → "tỷ lệ giờ tích luỹ / định mức trong 5 năm"
                       nhưng cột Trạng thái ngay cạnh lại ghi "trong 2 năm"

Cách xử lý: định mức là CỘT DỮ LIỆU (`fact_cme_tich_luy.dinh_muc_gio`), không
phải hằng số trong code. Mỗi kỳ khai đúng định mức của kỳ đó và không chỗ nào
phải chọn hộ một trong ba con số. Bộ seed khai 48 — con số DUY NHẤT có căn cứ
pháp lý trong ba cái.

⚠️ CỘT "TRẠNG THÁI" TRỎ SANG SHEET "Rules Cảnh báo CME" KHÔNG CÓ TRONG TAY. Ở đây
dùng đúng thứ spec CÓ nói: ba ngưỡng màu (đỏ < 50% · vàng 50–99% · xanh >= 100%).
Khi có sheet rules thật thì sửa `common/status.py`, KHÔNG rải ngưỡng ra đây.
"""

from app.shared import gold

from ...common.status import gap_analysis, phan_tram_cme, tone_cme


class CmeProgressService:
    def __init__(self, repo):
        self.repo = repo

    def progress(self, nhan_vien=None) -> list[dict]:
        rows = self.repo.progress(gold.safe_str(nhan_vien) if nhan_vien else None)
        if rows is None:
            return []
        return [self._dong(r) for r in rows]

    def _dong(self, r: dict) -> dict:
        gio = r.get("so_gio_tich_luy")
        dinh_muc = r.get("dinh_muc_gio")
        pct = phan_tram_cme(gio, dinh_muc)

        return {
            "ma_nhan_vien": r.get("ma_nhan_vien"),
            "ten_nhan_vien": r.get("ten_nhan_vien") or r.get("ma_nhan_vien") or "—",
            "vai_tro": r.get("vai_tro"),
            "ma_phong_ban": r.get("ma_phong_ban"),
            "ten_phong_ban": r.get("ten_phong_ban"),
            # `so_gio_tich_luy` / `dinh_muc_gio` để None khi CHƯA NỘP KỲ NÀY —
            # không quy về 0. "0 giờ" là khẳng định người đó chưa học giờ nào;
            # None là "kỳ này chưa có số liệu", và hai chuyện đó khác nhau.
            "so_gio_tich_luy": int(gio) if gio is not None else None,
            "dinh_muc_gio": int(dinh_muc) if dinh_muc is not None else None,
            # Nhãn "49/48" — cột "CME Hiện tại" của spec là một TỶ LỆ, nên hiện cả
            # tử lẫn mẫu. Chỉ hiện % thì người đọc không biết định mức đang là bao
            # nhiêu, mà đó đúng là con số spec tự mâu thuẫn.
            "cme_hien_tai": (f"{gio}/{dinh_muc}"
                             if gio is not None and dinh_muc else "—"),
            "phan_tram_hoan_thanh": pct,
            "trang_thai": tone_cme(pct),
            "gap_analysis": gap_analysis(pct, gio, dinh_muc),
            "thang_key": r.get("thang_key"),
            "so_hieu_cc_dt": r.get("so_hieu_cc_dt"),
            "ngay_cap_cc_dt": (str(r["ngay_cap_cc_dt"])
                               if r.get("ngay_cap_cc_dt") else None),
            "id_chung_chi_hanh_nghe": r.get("id_chung_chi_hanh_nghe"),
            "cchn_ngay_het_han": (str(r["cchn_ngay_het_han"])
                                  if r.get("cchn_ngay_het_han") else None),
        }
