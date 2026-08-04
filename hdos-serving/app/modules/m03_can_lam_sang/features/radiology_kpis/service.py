"""Business logic /radiology/kpis — 4 card theo spec M03.

    [0] Chỉ định hôm nay  (tổng, trend tách CT/MRI/XQ)
    [1] TAT CT thường     (phút, tại ngày báo cáo)
    [2] Hàng chờ CT       (BN, realtime — không lọc ngày)
    [3] PACS Storage      (%, kèm GB đã dùng / tổng)

ĐỔI ĐƠN VỊ card TAT: bản cũ hiện GIỜ (chia 60), giờ hiện PHÚT thẳng như spec. Lý do
là để card khớp đúng con số của công thức spec — người vận hành đối chiếu với báo
cáo Lab/PACS sẽ thấy cùng một số, không phải quy đổi trong đầu.

`status` để "info" cho 3 card đầu (chưa chốt ngưỡng — xem lab_kpis). Riêng PACS
Storage CÓ tô ngưỡng vì đây là chỉ số hạ tầng, ngưỡng đầy ổ là kỹ thuật thuần tuý
chứ không phải phán xét lâm sàng cần Bộ Y tế quy định.
"""

from app.shared.song_song import nap_truoc
from app.shared.trino_client import dmy

from .repository import RadiologyKpisRepository

CHUA_DOC_DUOC = "chưa đọc được kho dữ liệu"

# Nhóm hiện trên trend card "Chỉ định hôm nay" — tên phải khớp dim_nhom_dv_cdha.
NHOM_HIEN_TREND = (("CT", "CT"), ("MRI", "MRI"), ("X-quang", "XQ"))

# Ngưỡng cảnh báo dung lượng PACS. Đầy ổ là ngừng lưu ảnh DICOM nên cảnh báo sớm.
PACS_CANH_BAO_PCT = 80
PACS_NGUY_HIEM_PCT = 90


class RadiologyKpisService:
    def __init__(self, repo: RadiologyKpisRepository):
        self.repo = repo

    def kpis(self) -> list[dict]:
        # 5 truy vấn độc lập, câu nào cũng chạy → nạp trước song song, 4 card bên
        # dưới giữ nguyên logic và chỉ việc trúng cache.
        nap_truoc(
            lambda: self.repo.ngay_bao_cao("fact_cdha"),
            self.repo.chi_dinh_theo_modality,
            self.repo.tat_ct,
            self.repo.hang_cho_ct,
            self.repo.pacs_storage,
        )

        ngay = self.repo.ngay_bao_cao("fact_cdha")
        moc = f"ngày {dmy(ngay)}" if ngay else None
        return [
            self._card_chi_dinh(moc),
            self._card_tat_ct(),
            self._card_hang_cho_ct(),
            self._card_pacs(),
        ]

    def _card_chi_dinh(self, moc: str | None) -> dict:
        rows = self.repo.chi_dinh_theo_modality()
        card = {"label": "Chỉ định CĐHA", "value": 0, "status": "info"}
        if rows is None:
            return {**card, "trend": CHUA_DOC_DUOC}
        theo_nhom = {r["nhom"]: r["so_ca"] or 0 for r in rows}
        tong = sum(theo_nhom.values())
        chi_tiet = " · ".join(
            f"{tat}:{theo_nhom[ten]}" for ten, tat in NHOM_HIEN_TREND if theo_nhom.get(ten)
        )
        trend = " · ".join(x for x in (chi_tiet, moc) if x)
        return {**card, "value": tong, "trend": trend or "chưa có ca nào"}

    def _card_tat_ct(self) -> dict:
        row = self.repo.tat_ct()
        ngay = self.repo.ngay_bao_cao("fact_cdha")
        moc = f"ngày {dmy(ngay)}" if ngay else None
        card = {"label": "TAT CT thường", "value": 0, "unit": "phút", "status": "info"}
        if row is None:
            return {**card, "trend": CHUA_DOC_DUOC}
        if row.get("tat_phut") is None:
            return {**card, "trend": f"chưa có ca CT trả kết quả · {moc}" if moc else "chưa có dữ liệu"}
        return {**card, "value": row["tat_phut"],
                "trend": f"{row['so_ca']} ca · {moc}" if moc else f"{row['so_ca']} ca"}

    def _card_hang_cho_ct(self) -> dict:
        n = self.repo.hang_cho_ct()
        card = {"label": "Hàng chờ CT", "value": 0, "unit": "BN", "status": "info"}
        if n is None:
            return {**card, "trend": CHUA_DOC_DUOC}
        return {**card, "value": n, "trend": "đã chỉ định, chưa chụp"}

    def _card_pacs(self) -> dict:
        row = self.repo.pacs_storage()
        card = {"label": "PACS Storage", "value": 0, "unit": "%", "status": "info"}
        if row is None:
            return {**card, "trend": CHUA_DOC_DUOC}

        pct = row.get("ty_le_su_dung")
        da_dung, tong = row.get("dung_luong_da_dung_gb"), row.get("tong_dung_luong_gb")
        # Bên gửi tính sẵn ty_le_su_dung; chỉ tự tính khi họ để trống, và nhận nguyên
        # con số của họ khi có — để khớp dashboard giám sát PACS phía họ.
        if pct is None and da_dung is not None and tong:
            pct = round(float(da_dung) / float(tong) * 100, 2)
        if pct is None:
            return {**card, "trend": "chưa có số đo dung lượng"}

        pct = float(pct)
        status = ("critical" if pct >= PACS_NGUY_HIEM_PCT
                  else "warning" if pct >= PACS_CANH_BAO_PCT else "success")
        con_trong = f"{round(100 - pct, 1)}% còn trống"
        if da_dung is not None and tong:
            con_trong = f"{round(float(da_dung)):,}/{round(float(tong)):,} GB · {con_trong}".replace(",", ".")
        return {**card, "value": round(pct, 1), "status": status, "trend": con_trong}
