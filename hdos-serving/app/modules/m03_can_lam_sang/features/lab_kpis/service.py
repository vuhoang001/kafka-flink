"""Business logic /lab/kpis — 4 card theo spec M03.

    [0] Mẫu đang xử lý     (tổng, trend tách HH/SH/VS)
    [1] TAT Huyết học TB   (phút, tại ngày báo cáo)
    [2] TAT Sinh hóa TB    (phút, tại ngày báo cáo)
    [3] TAT Vi sinh TB     (phút, tại ngày báo cáo)

Card Vi sinh THÊM 28/07/2026. Trước đó chỉ có HH/SH trong khi card "Mẫu đang xử lý"
vẫn tách trend cả 3 nhóm (`NHOM_HIEN_TREND`) — Vi sinh có mẫu chạy, có ca trả kết
quả, nhưng TAT của nó không ở đâu trên màn hình. `tat_theo_nhom_xn()` vốn đã
GROUP BY toàn bộ nhóm nên không tốn thêm query nào.

ĐÃ BỎ card thứ 4 "Critical Values đợi ack" của bản mock: spec đánh dấu No — không
theo dõi được vì HIS không lưu mốc bác sĩ xác nhận (acknowledge), nên con số đó
không thể tính đúng. Danh sách critical values thì vẫn còn (/lab/critical-values),
chỉ bỏ phần đếm "đang đợi ack".

CŨNG BỎ ngưỡng chuẩn + cảnh báo màu trên 2 card TAT: spec đánh dấu No, còn chờ tra
quy định Bộ Y tế theo hạng bệnh viện. Ngưỡng theo nhóm XN vẫn hiện ở biểu đồ
/lab/tat (lấy từ `dim_nhom_xn.tat_tieu_chuan_phut`), chỉ card là chưa tô cảnh báo.

`status` để "info" cho cả 3 card — CÓ CHỦ Ý: tô success/warning là một phán xét,
mà ngưỡng để phán xét thì spec chưa chốt. Tô bừa còn tệ hơn không tô.
"""

from app.shared.song_song import nap_truoc
from app.shared.trino_client import dmy

from ...common.repository import NHOM_HUYET_HOC, NHOM_SINH_HOA, NHOM_VI_SINH
from .repository import LabKpisRepository

# Thứ tự nhóm hiện trên trend của card "Mẫu đang xử lý", theo đúng spec.
NHOM_HIEN_TREND = (
    (NHOM_HUYET_HOC, "HH"),
    (NHOM_SINH_HOA, "SH"),
    (NHOM_VI_SINH, "VS"),
)

CHUA_DOC_DUOC = "chưa đọc được kho dữ liệu"


class LabKpisService:
    def __init__(self, repo: LabKpisRepository):
        self.repo = repo

    def kpis(self) -> list[dict]:
        # 4 truy vấn độc lập của 4 card → nạp trước song song. `ngay_bao_cao` được
        # cả hai hàm dưới hỏi, cache lo phần trùng.
        nap_truoc(
            self.repo.mau_dang_xu_ly,
            lambda: self.repo.ngay_bao_cao("fact_ket_qua_xn"),
            self.repo.tong_moi_ngay,
            self.repo.tat_theo_nhom_xn,
        )
        return [self._card_mau_dang_xu_ly(), *self._cards_tat()]

    def _card_mau_dang_xu_ly(self) -> dict:
        """Mẫu đang xử lý CỦA NGÀY NEO (đổi 31/07/2026 theo yêu cầu chủ dự án).

        Thẻ hỏi "hôm nay có bao nhiêu mẫu còn đang chạy", drawer trả lời "tổng tồn
        của mọi ngày là bao nhiêu" — xem `repository.mau_dang_xu_ly`. Vì hai phạm
        vi khác nhau nên `trend` PHẢI nói ra cả hai, nếu không hai con số cạnh nhau
        trông như mâu thuẫn:

            18 · HH:5 · SH:11 · VS:2 · ngày 31/07 (tồn mọi ngày: 42)

        Phần "(tồn mọi ngày: N)" chỉ hiện khi N > số của hôm nay — bằng nhau thì
        thêm vào chỉ là nhiễu.
        """
        rows = self.repo.mau_dang_xu_ly()
        card = {"label": "Mẫu đang xử lý", "value": 0, "status": "info"}
        if rows is None:
            return {**card, "trend": CHUA_DOC_DUOC}

        theo_nhom = {r["nhom"]: r["so_mau"] or 0 for r in rows}
        tong = sum(theo_nhom.values())
        ngay = self.repo.ngay_bao_cao("fact_ket_qua_xn")
        moc = f"ngày {dmy(ngay)}" if ngay else None

        # Chỉ liệt kê nhóm CÓ mẫu — "HH:0 SH:0 VS:0" chiếm chỗ mà không nói gì.
        phan = [
            f"{viet_tat}:{theo_nhom[ten]}"
            for ten, viet_tat in NHOM_HIEN_TREND if theo_nhom.get(ten)
        ]
        if not phan:
            phan = ["hôm nay chưa có mẫu mới"]
        if moc:
            phan.append(moc)

        ton = self.repo.tong_moi_ngay()
        if ton is not None and ton > tong:
            phan.append(f"tồn mọi ngày: {ton}")

        return {**card, "value": tong, "trend": " · ".join(phan)}

    def _cards_tat(self) -> list[dict]:
        """3 card TAT, lấy từ CÙNG câu query với biểu đồ /lab/tat để không lệch nhau.

        Vi sinh CHƯA có `dim_nhom_xn.tat_tieu_chuan_phut`, nên card của nó hiện TAT
        thực tế mà không có ngưỡng để so — đúng như 2 card kia, vốn cũng đã bỏ phần
        tô cảnh báo vì spec chưa chốt ngưỡng. Drawer drill-down nói rõ chuyện thiếu
        ngưỡng này, ở đây không cần lặp lại.
        """
        rows = self.repo.tat_theo_nhom_xn()
        ngay = self.repo.ngay_bao_cao("fact_ket_qua_xn")
        moc = f"ngày {dmy(ngay)}" if ngay else None

        theo_nhom = {r["nhom"]: r for r in rows} if rows else {}
        cards = []
        for ten in (NHOM_HUYET_HOC, NHOM_SINH_HOA, NHOM_VI_SINH):
            card = {"label": f"TAT {ten} TB", "value": 0, "unit": "phút", "status": "info"}
            if rows is None:
                cards.append({**card, "trend": CHUA_DOC_DUOC})
                continue
            row = theo_nhom.get(ten)
            if row is None or row["tat_thuc_te_phut"] is None:
                # Đọc được nhưng nhóm này chưa có ca nào trả kết quả trong ngày —
                # khác hẳn "không đọc được", nên nói khác đi.
                cards.append({**card, "trend": f"chưa có ca trả kết quả · {moc}" if moc else "chưa có dữ liệu"})
                continue
            cards.append({
                **card,
                "value": row["tat_thuc_te_phut"],
                "trend": f"{row['so_ca']} ca · {moc}" if moc else f"{row['so_ca']} ca",
            })
        return cards
