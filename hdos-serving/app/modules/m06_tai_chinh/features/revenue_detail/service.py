"""Business logic /revenue/detail — modal danh sách mở ra khi bấm card doanh thu.

Spec ghi ở dòng "DOANH THU THÁNG HIỆN TẠI": "Khi click vào Card Hệ thống sẽ hiển
thị ra Modal danh sách". Đây là endpoint của modal đó, dùng chung cho cả card ngày
lẫn card tháng — `ky=ngay|thang` quyết định khoảng, đúng hai khoảng mà hai card
đang cộng.

MẶC ĐỊNH CHỈ HIỆN DÒNG DOANH THU (`chi_doanh_thu=true`), vì modal mở ra từ một
card doanh thu và tổng của nó PHẢI bằng con số trên card. Muốn xem cả tạm ứng /
hoàn ứng / miễn giảm thì tắt cờ đó — lúc ấy tổng sẽ KHÁC card, và nhãn nói rõ
điều đó thay vì để người đọc tự phát hiện.
"""

import calendar

from app.shared import gold
from app.shared.song_song import nap_truoc
from app.shared.tien import nhan_tien

from ...common.repository import LOAI_PHIEU
from .repository import RevenueDetailRepository

TRANG_MAC_DINH, TRANG_TRAN = 20, 200
CHUA_DOC_DUOC = "chưa đọc được kho dữ liệu"
KY_NGAY, KY_THANG = "ngay", "thang"


class RevenueDetailService:
    def __init__(self, repo: RevenueDetailRepository):
        self.repo = repo

    def detail(self, ky=None, doi_tuong_key=None, ma_phong_ban=None,
               loai_phieu=None, chi_doanh_thu=None, limit=None, offset=None) -> dict:
        ky = ky if ky in (KY_NGAY, KY_THANG) else KY_NGAY
        n = gold.safe_limit(limit, default=TRANG_MAC_DINH, maximum=TRANG_TRAN)
        off = max(0, int(offset or 0))
        # Cờ mặc định BẬT: modal mở từ card doanh thu nên tổng phải khớp card.
        chi_dt = True if chi_doanh_thu is None else bool(chi_doanh_thu)
        dt = self._so(doi_tuong_key)
        khoa = gold.safe_str(ma_phong_ban) if ma_phong_ban else None
        # Kiểm loại phiếu theo DANH MỤC ĐÓNG thay vì tin `safe_str`: chuỗi lạ chỉ
        # làm bảng rỗng, và người dùng không hiểu vì sao — trả về None thì bộ lọc
        # bị bỏ qua và nhãn nói rõ đang xem tất cả.
        lp = loai_phieu if loai_phieu in LOAI_PHIEU else None

        ngay = self.repo.ngay_bao_cao()
        if ngay is None:
            return self._rong(ky, n, off, CHUA_DOC_DUOC, chi_dt, dt, khoa, lp)

        tu, den = self._khoang(ngay, ky)
        # BA truy vấn độc lập (khoảng ngày đã tính xong) → song song. Danh mục lọc
        # đi cùng lượt này chứ không gọi sau: nó không phụ thuộc kết quả của hai
        # câu kia, nối đuôi thì drawer chờ thêm đúng một vòng Trino để dựng được
        # hai cái dropdown.
        nap_truoc(
            lambda: self.repo.danh_sach(tu, den, dt, khoa, lp, chi_dt, n, off),
            lambda: self.repo.tong_hop(tu, den, dt, khoa, lp, chi_dt),
            lambda: self.repo.tuy_chon_loc(tu, den, chi_dt),
        )

        rows = self.repo.danh_sach(tu, den, dt, khoa, lp, chi_dt, n, off)
        tong = self.repo.tong_hop(tu, den, dt, khoa, lp, chi_dt)
        if rows is None:
            return self._rong(ky, n, off, CHUA_DOC_DUOC, chi_dt, dt, khoa, lp,
                              tu=tu, den=den)
        return {
            "items": [self._row(r) for r in rows],
            "total": (tong or {}).get("tong_dong") or 0,
            "limit": n, "offset": off,
            "ky": ky, "tu": self._iso(tu), "den": self._iso(den),
            "nhan": self._nhan(den, ky, chi_dt),
            "chi_doanh_thu": chi_dt,
            "doi_tuong_key": dt, "ma_phong_ban": khoa, "loai_phieu": lp,
            "tuy_chon": self._tuy_chon(self.repo.tuy_chon_loc(tu, den, chi_dt)),
            "tong_hop": {
                "so_phieu": (tong or {}).get("so_phieu") or 0,
                "so_benh_nhan": (tong or {}).get("so_benh_nhan") or 0,
                "tong_tien": float((tong or {}).get("tong_tien") or 0),
                "tong_tien_nhan": nhan_tien(float((tong or {}).get("tong_tien") or 0)),
                "tong_bhyt": float((tong or {}).get("tong_bhyt") or 0),
                "tong_bh_tu": float((tong or {}).get("tong_bh_tu") or 0),
                "tong_bn": float((tong or {}).get("tong_bn") or 0),
            },
        }

    # ── Tiện ích ─────────────────────────────────────────────────────────────
    @staticmethod
    def _tuy_chon(rows: list[dict] | None) -> dict:
        """Một câu UNION ALL → hai danh mục tách theo cột `loai`.

        Tách ở Python chứ không bắt front-end tự lọc mảng: hình dạng `{khoa: [],
        doi_tuong: []}` là thứ hai cái `<Select>` dùng thẳng, còn một mảng phẳng
        kèm cột phân loại thì mỗi màn tự lọc một kiểu.

        Đọc được nhưng kỳ rỗng ⇒ hai mảng rỗng, KHÁC với không đọc được (repo trả
        None) — lúc đó dropdown không có lựa chọn nào là đúng, vì bảng cũng không
        có dòng nào để lọc.
        """
        khoa, doi_tuong = [], []
        for r in rows or []:
            if r["loai"] == "khoa":
                khoa.append({"ma_phong_ban": r["ma"], "ten_phong_ban": r["ten"],
                             "so_dong": r["so_dong"]})
            else:
                # `ma` là varchar vì UNION ALL buộc hai nhánh cùng kiểu; đổi lại
                # int ở đây để front-end gửi `doi_tuong_key` đúng kiểu backend chờ.
                doi_tuong.append({"doi_tuong_key": int(r["ma"]),
                                  "ten_doi_tuong": r["ten"],
                                  "so_dong": r["so_dong"]})
        return {"khoa": khoa, "doi_tuong": doi_tuong}

    @staticmethod
    def _row(r: dict) -> dict:
        s = str(r["date_key"])
        return {
            "id_thu_ngan": r["id_thu_ngan"], "so_phieu": r["so_phieu"],
            "loai_phieu": r["loai_phieu"], "la_doanh_thu": bool(r["la_doanh_thu"]),
            "ngay": f"{s[:4]}-{s[4:6]}-{s[6:]}",
            "gio": f"{r['time_key'] // 100:02d}:{r['time_key'] % 100:02d}",
            "ma_benh_nhan": r["ma_benh_nhan"], "ten_benh_nhan": r.get("ten_benh_nhan"),
            "ma_phong_ban": r["ma_phong_ban"], "ten_phong_ban": r.get("ten_phong_ban"),
            "ma_dich_vu": r.get("ma_dich_vu") or None,
            "ten_dich_vu": r.get("ten_dich_vu"),
            "loai_dich_vu": r.get("loai_dich_vu"),
            "doi_tuong_key": r.get("doi_tuong_key"),
            "ten_doi_tuong": r.get("ten_doi_tuong"),
            # Ngoại trú thì cột này NULL — đó là thông tin (ca không nằm viện),
            # không phải thiếu dữ liệu.
            "luot_dieu_tri_id": r.get("luot_dieu_tri_id"),
            "thanh_tien": float(r["thanh_tien"] or 0),
            "bhyt_tra": float(r["bhyt_tra"] or 0),
            "bh_tu_tra": float(r.get("bh_tu_tra") or 0),
            "bn_tra": float(r["bn_tra"] or 0),
            "bncct": float(r["bncct"] or 0),
            "bntt": float(r["bntt"] or 0),
        }

    @staticmethod
    def _so(v) -> int | None:
        try:
            return int(v)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _khoang(ngay_key: int, ky: str) -> tuple[int, int]:
        if ky == KY_NGAY:
            return ngay_key, ngay_key
        return ngay_key // 100 * 100 + 1, ngay_key

    @staticmethod
    def _iso(ngay_key: int) -> str:
        s = str(ngay_key)
        return f"{s[:4]}-{s[4:6]}-{s[6:]}"

    @staticmethod
    def _nhan(den: int, ky: str, chi_dt: bool) -> str:
        s = str(den)
        if ky == KY_NGAY:
            nhan = f"ngày {s[6:]}/{s[4:6]}"
        else:
            het = calendar.monthrange(den // 10000, den // 100 % 100)[1]
            nhan = f"tháng {s[4:6]}/{s[:4]}"
            if den % 100 < het:
                nhan += f" (lũy kế tới {s[6:]}/{s[4:6]})"
        # Nói rõ khi ĐANG XEM CẢ PHIẾU KHÔNG PHẢI DOANH THU: lúc đó tổng của modal
        # cố tình khác con số trên card vừa bấm vào.
        return nhan if chi_dt else f"{nhan} · gồm cả phiếu không ghi nhận doanh thu"

    def _rong(self, ky, n, off, nhan, chi_dt, dt, khoa, lp, tu=None, den=None) -> dict:
        return {"items": [], "total": 0, "limit": n, "offset": off, "ky": ky,
                "tu": self._iso(tu) if tu else None,
                "den": self._iso(den) if den else None,
                "nhan": nhan, "chi_doanh_thu": chi_dt, "doi_tuong_key": dt,
                "ma_phong_ban": khoa, "loai_phieu": lp,
                # Giữ nguyên HÌNH DẠNG kể cả khi không đọc được: front-end đọc
                # `tuy_chon.khoa` vô điều kiện, thiếu key là hỏng cả drawer chứ
                # không chỉ mất dropdown.
                "tuy_chon": {"khoa": [], "doi_tuong": []},
                "tong_hop": {"so_phieu": 0, "so_benh_nhan": 0, "tong_tien": 0.0,
                             "tong_tien_nhan": nhan_tien(0), "tong_bhyt": 0.0,
                             "tong_bh_tu": 0.0, "tong_bn": 0.0}}
