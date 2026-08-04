"""Business logic /revenue/breakdown — cơ cấu doanh thu theo đối tượng thanh toán.

KỲ MẶC ĐỊNH LÀ NGÀY BÁO CÁO, đổi được sang tháng bằng `ky=thang`. Spec viết câu
SQL lọc `d.date_key = @today` kèm ghi chú "đổi sang lọc tháng nếu cần" — nên cả
hai đều nằm trong phạm vi, và tham số hoá là cách duy nhất để card "Doanh thu hôm
nay" và biểu đồ cạnh nó cộng ra CÙNG một số khi người dùng đang xem cùng một kỳ.

`nhom` ("Có BH" / "Không BH") được gộp sẵn ở đây, không để front-end tự cộng: hai
bên tự cộng là hai bên có đường để lệch, và nhóm là thứ ban giám đốc nhìn trước
cả bốn đối tượng chi tiết.
"""

import calendar

from app.shared.tien import nhan_tien
from .repository import RevenueBreakdownRepository

CHUA_DOC_DUOC = "chưa đọc được kho dữ liệu"
KY_NGAY, KY_THANG = "ngay", "thang"


class RevenueBreakdownService:
    def __init__(self, repo: RevenueBreakdownRepository):
        self.repo = repo

    def breakdown(self, ky: str | None = None) -> dict:
        ky = ky if ky in (KY_NGAY, KY_THANG) else KY_NGAY
        ngay = self.repo.ngay_bao_cao()
        if ngay is None:
            return {"items": [], "ky": ky, "nhan": CHUA_DOC_DUOC, "tong": 0,
                    "theo_nhom": []}

        tu, den = self._khoang(ngay, ky)
        rows = self.repo.theo_doi_tuong(tu, den)
        if rows is None:
            return {"items": [], "ky": ky, "nhan": CHUA_DOC_DUOC, "tong": 0,
                    "theo_nhom": []}

        tong = sum(float(r["doanh_thu"] or 0) for r in rows)
        items = [{
            "doi_tuong_key": r["doi_tuong_key"],
            "ten_doi_tuong": r["ten_doi_tuong"],
            "nhom": r["nhom"],
            "doanh_thu": float(r["doanh_thu"] or 0),
            "ty_le_pct": self._pct(r["doanh_thu"], tong),
            "bhyt_tra": float(r["bhyt_tra"] or 0),
            "bh_tu_tra": float(r.get("bh_tu_tra") or 0),
            "bncct": float(r["bncct"] or 0),
            "bntt": float(r["bntt"] or 0),
            "so_dong": r["so_dong"],
        } for r in rows]

        nhom = {}
        for it in items:
            g = nhom.setdefault(it["nhom"] or "Chưa phân nhóm",
                                {"nhom": it["nhom"] or "Chưa phân nhóm",
                                 "doanh_thu": 0.0, "so_dong": 0})
            g["doanh_thu"] += it["doanh_thu"]
            g["so_dong"] += it["so_dong"]
        for g in nhom.values():
            g["ty_le_pct"] = self._pct(g["doanh_thu"], tong)

        return {"ky": ky, "tu": self._iso(tu), "den": self._iso(den),
                "nhan": self._nhan(tu, den, ky), "tong": tong,
                "tong_nhan": nhan_tien(tong), "items": items,
                "theo_nhom": sorted(nhom.values(),
                                    key=lambda g: g["doanh_thu"], reverse=True)}

    @staticmethod
    def _khoang(ngay_key: int, ky: str) -> tuple[int, int]:
        """Khoảng ngày của kỳ. Tháng chặn trên bằng NGÀY BÁO CÁO, không phải cuối
        tháng — biểu đồ phải cộng trên cùng tập với card "doanh thu tháng"."""
        if ky == KY_NGAY:
            return ngay_key, ngay_key
        return ngay_key // 100 * 100 + 1, ngay_key

    @staticmethod
    def _pct(v, tong) -> float | None:
        """None khi kỳ chưa có đồng nào — 0% là một khẳng định về cơ cấu, còn
        None là "chưa có gì để chia"."""
        if not tong:
            return None
        return round(float(v or 0) / tong * 100, 1)

    @staticmethod
    def _iso(ngay_key: int) -> str:
        s = str(ngay_key)
        return f"{s[:4]}-{s[4:6]}-{s[6:]}"

    @classmethod
    def _nhan(cls, tu: int, den: int, ky: str) -> str:
        if ky == KY_NGAY:
            return f"ngày {str(den)[6:]}/{str(den)[4:6]}"
        het = calendar.monthrange(den // 10000, den // 100 % 100)[1]
        chua_het = den % 100 < het
        return (f"tháng {str(den)[4:6]}/{str(den)[:4]}"
                + (f" (lũy kế tới {str(den)[6:]}/{str(den)[4:6]})" if chua_het else ""))
