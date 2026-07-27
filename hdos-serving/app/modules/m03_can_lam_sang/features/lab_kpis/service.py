"""Business logic /lab/kpis — 3 card theo spec M03.

    [0] Mẫu đang xử lý     (tổng, trend tách HH/SH/VS)
    [1] TAT Huyết học TB   (phút, tại ngày báo cáo)
    [2] TAT Sinh hóa TB    (phút, tại ngày báo cáo)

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
        return [self._card_mau_dang_xu_ly(), *self._cards_tat()]

    def _card_mau_dang_xu_ly(self) -> dict:
        rows = self.repo.mau_dang_xu_ly()
        card = {"label": "Mẫu đang xử lý", "value": 0, "status": "info"}
        if rows is None:
            return {**card, "trend": CHUA_DOC_DUOC}

        theo_nhom = {r["nhom"]: r["so_mau"] or 0 for r in rows}
        tong = sum(theo_nhom.values())
        # Chỉ liệt kê nhóm CÓ mẫu — "HH:0 SH:0 VS:0" chiếm chỗ mà không nói gì.
        chi_tiet = " · ".join(
            f"{viet_tat}:{theo_nhom[ten]}" for ten, viet_tat in NHOM_HIEN_TREND if theo_nhom.get(ten)
        )
        return {**card, "value": tong, "trend": chi_tiet or "chưa có mẫu nào đang xử lý"}

    def _cards_tat(self) -> list[dict]:
        """2 card TAT, lấy từ CÙNG câu query với biểu đồ /lab/tat để không lệch nhau."""
        rows = self.repo.tat_theo_nhom_xn()
        ngay = self.repo.ngay_bao_cao("fact_ket_qua_xn", "t_tra_kq")
        moc = f"ngày {dmy(ngay)}" if ngay else None

        theo_nhom = {r["nhom"]: r for r in rows} if rows else {}
        cards = []
        for ten in (NHOM_HUYET_HOC, NHOM_SINH_HOA):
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
