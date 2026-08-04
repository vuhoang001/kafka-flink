"""Business logic /kpis/detail — bấm vào card KPI thì ra danh sách đứng sau nó.

BỐN CARD, BA HẠT MÃ + MỘT HẠT LÔ. Đây là điểm phải nhớ:

    Tổng mã thuốc · Hết kho A-V · Sắp hết (<Min)   → đếm MÃ  → `items`
    Sắp hết hạn 30 ngày                            → đếm LÔ  → `lo`

Card 4 đếm lô vì cùng một mặt hàng có thể có lô cận date và lô hạn còn dài — gộp
về mã thì mất đúng thông tin cần để xuất hàng. `don_vi` trong response nói rõ
đơn vị của `total` để giao diện không ghi nhầm "5 mã" cho một con số đếm lô.

ĐIỀU KIỆN LỌC LẤY TỪ `repository.LOC`, CHÉP ĐÚNG từ câu đếm của card. Drill-down
mà lọc khác card là lỗi kinh điển: card báo 6, bảng ra 8 dòng, và không ai biết
tin số nào.

HAI TỔNG, ĐỪNG LẪN — thêm 28/07/2026 cùng bộ lọc phụ trong drawer:
    `total_card`  điều kiện CARD, KHÔNG kèm bộ lọc phụ → luôn khớp con số trên card
    `total`       điều kiện card + BỘ LỌC PHỤ           → mẫu số phân trang
Bộ lọc trong drawer THU HẸP tập của card, không đổi sang tập khác — nên
`total <= total_card` luôn đúng. Hiện `total_card` ở tiêu đề drawer để người dùng
biết mình đang xem một phần của bao nhiêu.
"""

from functools import partial

from fastapi import HTTPException

from app.shared import gold
from app.shared.song_song import nap_truoc

from ..stock_kpis.service import _dmy
from ..stock_list.service import (
    ABC_HOP_LE,
    CHUA_PHAN_LOAI,
    VEN_HOP_LE,
    StockListService,
)
from .repository import (
    LOAI_CAN_DATE,
    LOAI_HET_KHO_AV,
    LOAI_SAP_HET,
    LOAI_TONG_MA,
    KpiDetailRepository,
)

NHAN = {
    LOAI_TONG_MA: "Tổng mã thuốc/VTYT đang theo dõi",
    LOAI_HET_KHO_AV: "Hết kho — nhóm A hoặc V (cần đặt khẩn)",
    LOAI_SAP_HET: "Dưới định mức tối thiểu",
    LOAI_CAN_DATE: "Lô còn hạn ≤ 30 ngày (ưu tiên xuất trước — FEFO)",
}
DON_VI = {LOAI_CAN_DATE: "lô"}          # còn lại là "mã"

TRANG_MAC_DINH = 20
TRANG_TRAN = 200


class KpiDetailService:
    def __init__(self, repo: KpiDetailRepository):
        self.repo = repo

    def detail(self, loai: str | None, tim=None, abc=None, ven=None,
               phan_loai=None, kho=None, limit=None, offset=None) -> dict:
        lo_ai = (loai or LOAI_TONG_MA).strip().lower()
        if lo_ai not in NHAN:
            # 400 chứ không lặng lẽ về mặc định: đây là tham số MÁY gọi máy (card
            # nào mở drawer nào), khác bộ lọc `status` do người dùng bấm. Trả bừa
            # danh sách khác thì người xem tưởng card đó có ngần ấy dòng.
            raise HTTPException(
                400, f"loai phải là một trong {sorted(NHAN)} (nhận: {loai!r})")

        loc = {
            "abc": StockListService._trong(abc, ABC_HOP_LE),
            "ven": StockListService._trong(ven, VEN_HOP_LE),
            "phan_loai": gold.safe_str(phan_loai) if phan_loai else None,
            "kho": gold.safe_str(kho) if kho else None,
            "tim": gold.safe_str(tim) if tim else None,
        }
        n = gold.safe_limit(limit, default=TRANG_MAC_DINH, maximum=TRANG_TRAN)
        off = max(0, int(offset or 0))
        # 4 truy vấn của lượt này độc lập nhau: ngày chốt kho + 3 câu của ĐÚNG
        # nhánh sẽ chạy (`lo_ai` đã chốt ở trên nên biết trước là nhánh nào). Chỉ
        # nạp nhánh được chọn — nạp cả hai là chạy thừa nguyên một nửa.
        if lo_ai == LOAI_CAN_DATE:
            cua_nhanh = (partial(self.repo.theo_lo, loc, n, off),
                         partial(self.repo.dem_lo, loc),
                         partial(self.repo.dem_lo, {}))
        else:
            cua_nhanh = (partial(self.repo.theo_ma, lo_ai, loc, n, off),
                         partial(self.repo.dem_ma, lo_ai, loc),
                         partial(self.repo.dem_ma, lo_ai, {}))
        nap_truoc(self.repo.ngay_chot, *cua_nhanh)

        ngay = self.repo.ngay_chot()
        ket = {
            "items": [], "lo": [], "loai": lo_ai, "loai_label": NHAN[lo_ai],
            "don_vi": DON_VI.get(lo_ai, "mã"),
            "limit": n, "offset": off,
            "loc": {k: v for k, v in loc.items() if v},
            "ngay_chot": ngay,
            "ngay_label": f"kho chốt {_dmy(ngay)}" if ngay else None,
        }

        if lo_ai == LOAI_CAN_DATE:
            rows = self.repo.theo_lo(loc, n, off)
            ket["lo"] = [self._lo(r) for r in rows] if rows else []
            ket["total"] = self.repo.dem_lo(loc) or 0
            ket["total_card"] = self.repo.dem_lo({}) or 0
        else:
            rows = self.repo.theo_ma(lo_ai, loc, n, off)
            # Dùng LẠI đúng bộ mapping của bảng tồn kho: cùng một mặt hàng hiện ở
            # hai chỗ thì phải ra cùng con số, kể cả khi ai đó đổi cách tính.
            ket["items"] = [StockListService._mat_hang(r) for r in rows] if rows else []
            ket["total"] = self.repo.dem_ma(lo_ai, loc) or 0
            ket["total_card"] = self.repo.dem_ma(lo_ai, {}) or 0
        return ket

    @staticmethod
    def _lo(r: dict) -> dict:
        abc = r.get("ma_nhom_abc") or CHUA_PHAN_LOAI
        ven = r.get("ma_nhom_ven") or CHUA_PHAN_LOAI
        return {
            "ma_thuoc_vtyt": r["ma_thuoc_vtyt"],
            "ten_thuoc_vtyt": r.get("ten_thuoc_vtyt"),
            "don_vi_tinh": r.get("don_vi_tinh"),
            "abc_ved": f"{abc}-{ven}",
            "so_lo": r["so_lo"],
            "ma_kho": r["ma_kho"],
            "ten_kho": r.get("ten_kho"),
            "sl_ton_kho": r.get("sl_ton_kho") or 0,
            "han_su_dung": r.get("han_su_dung"),
            "so_ngay_con_han": r.get("so_ngay_con_han"),
        }
