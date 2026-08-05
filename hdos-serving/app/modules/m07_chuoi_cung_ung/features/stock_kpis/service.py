"""Business logic /kpis — 4 card theo spec kho thuốc/VTYT.

    [0] Tổng mã thuốc        (SKU đang quản lý, đã phân loại ABC hoặc VEN)
    [1] Hết kho A-V          (mã giá trị cao / sống còn đã hết tồn → đặt khẩn)
    [2] Sắp hết (<Min)       (0 < tồn < định mức tối thiểu)
    [3] Sắp hết hạn 30 ngày  (số LÔ còn tồn, hạn ≤ 30 ngày)

VÌ SAO `status` Ở ĐÂY CÓ MÀU, khác m03/m04 (để "info" hết): hai module kia phải
trung tính vì ngưỡng của chúng là PHÁN XÉT chưa được chốt (bao nhiêu phần trăm
tai biến thì đáng báo động?). Ba card cảnh báo ở đây thì không có ngưỡng nào để
tranh cãi — chúng đếm số mã đã VƯỢT một ranh giới do chính bệnh viện đặt
(`sl_ton_min`) hoặc đã về 0. Tô màu khi > 0 là mô tả sự việc, không phải chấm
điểm. Khi = 0 thì về "info": màu đỏ trên một con số 0 làm người trực mất phản xạ
với màu đỏ thật.

CARD 1 KHÔNG TÔ MÀU trong mọi trường hợp — nó là quy mô danh mục, không phải
cảnh báo.
"""

from app.shared.song_song import nap_truoc

from .repository import StockKpisRepository

CHUA_DOC_DUOC = "chưa đọc được kho dữ liệu"


def _dmy(ngay_key: int | None) -> str | None:
    """20260727 → '27/07'. `trino_client.dmy` nhận chuỗi ISO nên không dùng lại được."""
    if not ngay_key:
        return None
    s = str(ngay_key)
    return f"{s[6:8]}/{s[4:6]}"


class StockKpisService:
    def __init__(self, repo: StockKpisRepository):
        self.repo = repo

    def kpis(self) -> list[dict]:
        # 3 truy vấn độc lập, câu nào cũng chạy → nạp trước song song.
        nap_truoc(self.repo.ngay_chot, self.repo.tong_hop_danh_muc, self.repo.lo_can_date)

        ngay = self.repo.ngay_chot()
        moc = f"chốt {_dmy(ngay)}" if ngay else None
        tong_hop = self.repo.tong_hop_danh_muc()
        return [
            self._card_tong_ma(tong_hop, moc),
            self._card_het_kho_av(tong_hop, moc),
            self._card_sap_het(tong_hop, moc),
            self._card_can_date(moc),
        ]

    # ── Card 1 ───────────────────────────────────────────────────────────────
    def _card_tong_ma(self, th: dict | None, moc: str | None) -> dict:
        card = {"label": "Tổng mã thuốc", "value": 0, "status": "info"}
        if th is None:
            return {**card, "trend": CHUA_DOC_DUOC}
        tong_ma, tong_dm = th["tong_ma"] or 0, th["tong_danh_muc"] or 0
        # Nói rõ phần CHƯA phân loại thay vì giấu đi: chênh lệch giữa hai số là
        # việc phải làm của phòng Dược, mà card này là chỗ duy nhất nhìn thấy nó.
        chua = tong_dm - tong_ma
        phan = ["ABC-VEN phân loại"]
        if chua > 0:
            phan.append(f"{chua} mã chưa phân loại")
        if moc:
            phan.append(moc)
        return {**card, "value": tong_ma, "trend": " · ".join(phan)}

    # ── Card 2 ───────────────────────────────────────────────────────────────
    def _card_het_kho_av(self, th: dict | None, moc: str | None) -> dict:
        card = {"label": "Hết kho A-V", "value": 0, "status": "info"}
        if th is None:
            return {**card, "trend": CHUA_DOC_DUOC}
        so = th["het_kho_av"] or 0
        tong_het = th["het_kho"] or 0
        if so == 0:
            phan = [f"{tong_het} mã hết kho, không mã nào A/V"] if tong_het else ["không có mã nào hết kho"]
            return {**card, "trend": " · ".join(phan + ([moc] if moc else []))}
        phan = ["cần đặt khẩn"]
        if tong_het > so:
            phan.append(f"{tong_het} mã hết kho tổng cộng")
        if moc:
            phan.append(moc)
        return {**card, "value": so, "status": "critical", "trend": " · ".join(phan)}

    # ── Card 3 ───────────────────────────────────────────────────────────────
    def _card_sap_het(self, th: dict | None, moc: str | None) -> dict:
        card = {"label": "Sắp hết (<Min)", "value": 0, "status": "info"}
        if th is None:
            return {**card, "trend": CHUA_DOC_DUOC}
        so = th["sap_het"] or 0
        phan = ["dưới định mức tối thiểu" if so else "mọi mã đều trên định mức"]
        if moc:
            phan.append(moc)
        return {**card, "value": so,
                "status": "warning" if so else "info", "trend": " · ".join(phan)}

    # ── Card 4 ───────────────────────────────────────────────────────────────
    def _card_can_date(self, moc: str | None) -> dict:
        card = {"label": "Sắp hết hạn 30 ngày", "value": 0, "status": "info"}
        so = self.repo.lo_can_date()
        if so is None:
            return {**card, "trend": CHUA_DOC_DUOC}
        # KHÔNG có `unit` (bỏ chữ "lô" cạnh con số, 05/08/2026 — theo yêu cầu).
        #
        # ⚠️ Con số này VẪN LÀ SỐ LÔ, không phải số mã: ba card trên đếm mã, card
        # này đếm lô — một mặt hàng có ba lô cận date thì đếm 3. Đơn vị thật nằm ở
        # `don_vi` của `/kpis/detail?card=can_date` (drawer đọc trường đó, không đọc
        # `unit` của card) nên drill-down vẫn ghi đúng "lô". Đừng "sửa" chỗ này
        # bằng cách đổi truy vấn sang đếm mã cho khớp ba card kia — `lo_can_date()`
        # đếm lô là đúng nghiệp vụ FEFO, xuất hàng là xuất theo lô.
        phan = ["FEFO — ưu tiên xuất trước" if so else "không có gì cận date"]
        if moc:
            phan.append(moc)
        return {**card, "value": so,
                "status": "warning" if so else "info", "trend": " · ".join(phan)}
