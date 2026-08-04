"""Business logic /rcm/kpis — 3 card tab Revenue Cycle (chu kỳ doanh thu).

    [0] Clean Claim Rate — % hồ sơ sạch ngay lần gửi đầu   · mục tiêu ≥ 95%
    [1] Denial Rate      — % hồ sơ bị BHXH từ chối          · mục tiêu < 5%
    [2] Days in A/R      — số ngày TB thu hồi công nợ BHYT  · mục tiêu ≤ 45 ngày

BA CARD, MỘT MỤC TIÊU MỖI CARD, VÀ CHIỀU TỐT KHÁC NHAU: card 0 càng CAO càng tốt,
hai card sau càng THẤP càng tốt. Viết một chiều cho cả ba là chỗ sinh ra lỗi tô
màu ngược — cùng bài học `chieu_tot` của M10, chỉ khác là ở đây chiều được ghi
thẳng vào code vì chỉ có ba chỉ số và chúng cố định theo spec.

"PIPELINE 10 BƯỚC RCM" CỦA MÀN CŨ ĐÃ BỎ. Endpoint `/rcm` trước đây trả 10 bước
Registration → A/R với các con số mock; spec chốt lại tab này chỉ còn 3 card + một
bảng hồ sơ. Mười bước đó không có bảng nào đỡ: HIS không ghi mốc pre-auth /
eligibility / coding, nên mọi con số của chúng đều phải bịa.
"""

from app.shared.song_song import nap_truoc

from ...common.repository import (
    MUC_TIEU_CLEAN_CLAIM,
    MUC_TIEU_DAYS_AR,
    MUC_TIEU_DENIAL,
)
from .repository import RcmKpisRepository

CHUA_DOC_DUOC = "chưa đọc được kho dữ liệu"
CHUA_CO_DU_LIEU = "chưa có hồ sơ nào"


class RcmKpisService:
    def __init__(self, repo: RcmKpisRepository):
        self.repo = repo

    def kpis(self) -> list[dict]:
        # 3 truy vấn độc lập của 3 card → nạp trước song song.
        nap_truoc(self.repo.ton_dong, self.repo.clean_claim, self.repo.denial_va_ar)

        ton = self.repo.ton_dong()
        return [self._card_clean(), *self._card_denial_ar(ton)]

    # ── Card 0: clean claim rate ─────────────────────────────────────────────
    def _card_clean(self) -> dict:
        card = {"label": "Clean Claim Rate", "value": 0, "unit": "%", "status": "info"}
        rows = self.repo.clean_claim()
        if rows is None:
            return {**card, "trend": CHUA_DOC_DUOC}
        if not rows:
            return {**card, "trend": "chưa hồ sơ nào được gửi"}

        nay = rows[0]
        ty = round(nay["sach"] / nay["tong"] * 100, 1) if nay["tong"] else 0.0
        phan = [f"mục tiêu ≥ {MUC_TIEU_CLEAN_CLAIM:g}%"]
        phan += self._so_thang(ty, rows, lambda r: r["sach"] / r["tong"] * 100,
                               cao_la_tot=True)
        phan.append(f"{nay['sach']}/{nay['tong']} hồ sơ gửi trong tháng")
        phan.append(f"tháng {nay['thang'][5:]}/{nay['thang'][:4]}")
        return {**card, "value": ty,
                "status": "success" if ty >= MUC_TIEU_CLEAN_CLAIM else "warning",
                "trend": " · ".join(phan), "muc_tieu": MUC_TIEU_CLEAN_CLAIM,
                "thang": nay["thang"]}

    # ── Card 1 & 2: denial rate + days in A/R (cùng một tập hồ sơ) ───────────
    def _card_denial_ar(self, ton: dict | None) -> list[dict]:
        denial = {"label": "Denial Rate", "value": 0, "unit": "%", "status": "info"}
        ar = {"label": "Days in A/R", "value": 0, "unit": "ngày", "status": "info"}
        rows = self.repo.denial_va_ar()
        if rows is None:
            return [{**denial, "trend": CHUA_DOC_DUOC}, {**ar, "trend": CHUA_DOC_DUOC}]
        if not rows:
            nhan = "chưa hồ sơ nào có kết quả từ BHXH"
            return [{**denial, "trend": nhan}, {**ar, "trend": nhan}]

        nay = rows[0]
        nhan_ky = f"tháng {nay['thang'][5:]}/{nay['thang'][:4]}"
        cho = self._nhan_ton_dong(ton)

        ty = round(nay["tu_choi"] / nay["tong"] * 100, 1) if nay["tong"] else 0.0
        phan = [f"mục tiêu < {MUC_TIEU_DENIAL:g}%"]
        phan += self._so_thang(ty, rows, lambda r: r["tu_choi"] / r["tong"] * 100,
                               cao_la_tot=False)
        phan.append(f"{nay['tu_choi']}/{nay['tong']} hồ sơ đã có kết quả")
        phan.append(nhan_ky)
        denial = {**denial, "value": ty,
                  "status": "success" if ty < MUC_TIEU_DENIAL else "critical",
                  "trend": " · ".join(phan), "muc_tieu": MUC_TIEU_DENIAL,
                  "thang": nay["thang"]}

        ngay_tb = round(float(nay["ngay_tb"]), 1) if nay["ngay_tb"] is not None else None
        if ngay_tb is None:
            ar = {**ar, "trend": f"{CHUA_CO_DU_LIEU} · {nhan_ky}"}
        else:
            phan = [f"mục tiêu ≤ {MUC_TIEU_DAYS_AR} ngày"]
            phan += self._so_thang(ngay_tb, rows,
                                   lambda r: float(r["ngay_tb"] or 0),
                                   cao_la_tot=False, don_vi=" ngày")
            phan.append(f"lâu nhất {nay['ngay_max']} ngày")
            if cho:
                phan.append(cho)
            phan.append(nhan_ky)
            ar = {**ar, "value": ngay_tb,
                  "status": "success" if ngay_tb <= MUC_TIEU_DAYS_AR else "warning",
                  "trend": " · ".join(phan), "muc_tieu": MUC_TIEU_DAYS_AR,
                  "thang": nay["thang"]}
        return [denial, ar]

    # ── Tiện ích ─────────────────────────────────────────────────────────────
    @staticmethod
    def _so_thang(nay: float, rows: list[dict], lay, cao_la_tot: bool,
                  don_vi: str = "%") -> list[str]:
        """Phần "so với tháng trước" của `trend`.

        NÓI BẰNG CHỮ "tốt hơn / xấu đi", KHÔNG bằng mũi tên ▲▼: ba card này có hai
        chiều tốt ngược nhau, nên cùng một mũi tên lên sẽ là tin mừng ở card 0 và
        tin xấu ở card 1–2. Đọc lướt một hàng ba card mà phải nhớ chiều của từng
        cái là thiết kế mời người ta hiểu ngược (bài học card HAI Rate của M10).
        """
        if len(rows) < 2 or not rows[1].get("tong"):
            return ["chưa có tháng trước để so"]
        truoc = round(lay(rows[1]), 1)
        lech = nay - truoc
        if abs(lech) < 0.05:
            return [f"không đổi so với tháng {rows[1]['thang'][5:]}"]
        tot = (lech > 0) if cao_la_tot else (lech < 0)
        return [f"{'tốt hơn' if tot else 'xấu đi'} {abs(lech):.1f}{don_vi} "
                f"so với tháng {rows[1]['thang'][5:]}"]

    @staticmethod
    def _nhan_ton_dong(ton: dict | None) -> str | None:
        """"còn 6 chưa gửi · 19 đang chờ" — mẫu số ngầm của cả ba card.

        Thiếu con số này thì một days-in-A/R rất đẹp có thể chỉ nghĩa là phần lớn
        hồ sơ còn chưa gửi đi.
        """
        if not ton:
            return None
        phan = []
        if ton.get("chua_gui"):
            phan.append(f"{ton['chua_gui']} chưa gửi")
        if ton.get("dang_cho"):
            phan.append(f"{ton['dang_cho']} đang chờ BHXH")
        return " · ".join(phan) if phan else None
