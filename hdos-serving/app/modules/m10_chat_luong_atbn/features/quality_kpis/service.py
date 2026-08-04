"""Business logic /kpis — 3 card của màn Chất lượng & An toàn người bệnh.

    [0] 83 tiêu chí BYT — điểm TB toàn viện, kèm chênh lệch so với QUÝ trước
    [1] Sự cố y khoa trong tháng — tổng, kèm tách 4 mức NC0–NC3
    [2] HAI Rate — tỷ lệ nhiễm khuẩn bệnh viện tổng hợp trên 1000 ngày-nguy cơ

CARD "TỶ LỆ TIÊU CHÍ CÓ DỮ LIỆU TỰ ĐỘNG" ĐÃ BỎ — spec đánh dấu Display = "No".
Cột `nguon_du_lieu` vẫn được nạp và vẫn trả trong drill-down, nên dựng lại card đó
về sau là một câu `count_if(nguon_du_lieu = 'TU_DONG')`, không phải làm lại dữ liệu.

BỐN MỐC KỲ KHÁC NHAU TRÊN CÙNG MỘT MÀN HÌNH — và đó là lý do mỗi card mang NHÃN
KỲ RIÊNG thay vì một nhãn chung ở đầu trang:
    card 83 tiêu chí → QUÝ mới nhất có dữ liệu
    card sự cố       → THÁNG của mốc ghi nhận mới nhất
    card HAI Rate    → THÁNG mới nhất có dữ liệu giám sát
Ba nguồn số liệu do ba phòng nộp theo ba nhịp, và không có gì bảo đảm chúng cùng
kỳ. Gộp thành một nhãn "Quý 3/2026" ở đầu trang là hứa một điều không đúng.

`status` Ở ĐÂY: card 83 tiêu chí và HAI Rate CÓ màu vì chúng có ngưỡng đã được
định nghĩa từ bên ngoài (thang điểm của bộ tiêu chí; khuyến cáo WHO <5), không
phải phán xét của ta. Card sự cố thì KHÔNG tô đỏ theo tổng số: một bệnh viện báo
cáo NHIỀU sự cố mức nhẹ là dấu hiệu văn hoá an toàn TỐT, tô đỏ con số đó là
thưởng cho việc giấu sự cố. Chỉ tô cảnh báo khi có ca NC3 (tổn thương nặng).
"""

from app.shared.song_song import nap_truoc

from ...common.repository import HAI_HE_SO, HAI_NGUONG_TONG_HOP
from .repository import QualityKpisRepository

CHUA_DOC_DUOC = "chưa đọc được kho dữ liệu"
CHUA_CO_DU_LIEU = "chưa có dữ liệu kỳ nào"

# Mức NC3 = tổn thương nặng (cấp cứu / mất chức năng vĩnh viễn / tử vong).
NC_NANG = "NC3"
NC_NEAR_MISS = "NC0"


class QualityKpisService:
    def __init__(self, repo: QualityKpisRepository):
        self.repo = repo

    def kpis(self) -> list[dict]:
        # 4 truy vấn độc lập của 3 card → nạp trước song song, 3 hàm dưới trúng cache.
        nap_truoc(
            self.repo.diem_83_hai_ky,
            self.repo.su_co_theo_muc,
            self.repo.thang_neo,
            self.repo.hai_hai_ky,
        )
        return [self._card_83(), self._card_su_co(), self._card_hai()]

    # ── Card 1: 83 tiêu chí BYT ──────────────────────────────────────────────
    def _card_83(self) -> dict:
        card = {"label": "83 tiêu chí BYT", "value": 0, "status": "info"}
        rows = self.repo.diem_83_hai_ky()
        if rows is None:
            return {**card, "trend": CHUA_DOC_DUOC}
        if not rows:
            return {**card, "trend": CHUA_CO_DU_LIEU}

        nay = rows[0]
        truoc = rows[1] if len(rows) > 1 else None
        toi_da = nay.get("diem_toi_da") or 0
        diem = round(float(nay["diem_tb"]), 2)
        # Giá trị là CHUỖI "4.2/5" — thang điểm nằm ngay cạnh con số. Trả số trần
        # thì "4.2" trên thang 5 và "4.2" trên thang 10 trông giống hệt nhau.
        value = f"{diem}/{toi_da}" if toi_da else f"{diem}"

        phan = []
        if truoc is not None and truoc.get("diem_tb") is not None:
            lech = diem - round(float(truoc["diem_tb"]), 2)
            mui = "▲" if lech > 0 else ("▼" if lech < 0 else "▬")
            phan.append(f"{mui} {abs(lech):.2f} so với {truoc['ten_ky'] or truoc['ma_ky']}")
        else:
            # Nói thẳng là CHƯA SO ĐƯỢC. Để trống thì người đọc mặc định là "không
            # đổi", tức là suy ra một kết luận từ chỗ không có dữ liệu.
            phan.append("chưa có kỳ trước để so")
        # Mẫu số THẬT của phép trung bình, không phải 83. Kỳ đang chấm dở thì hai
        # con số này khác nhau, và đó là thông tin phải hiện.
        phan.append(f"{nay['so_tieu_chi']}/83 tiêu chí có số liệu")
        phan.append(nay["ten_ky"] or nay["ma_ky"])

        # Ngưỡng màu theo thang điểm của CHÍNH bộ tiêu chí (80% / 60% thang), không
        # phải hằng số 4 và 3: đổi phiên bản bộ tiêu chí là hai mốc này đi theo.
        status = "info"
        if toi_da:
            ty = diem / toi_da
            status = "success" if ty >= 0.8 else ("warning" if ty >= 0.6 else "critical")
        return {**card, "value": value, "status": status, "trend": " · ".join(phan),
                "diem": diem, "diem_toi_da": toi_da, "ma_ky": nay["ma_ky"]}

    # ── Card 2: sự cố y khoa trong tháng ─────────────────────────────────────
    def _card_su_co(self) -> dict:
        card = {"label": "Sự cố y khoa trong tháng", "value": 0, "status": "info"}
        rows = self.repo.su_co_theo_muc()
        if rows is None:
            return {**card, "trend": CHUA_DOC_DUOC}
        thang = self.repo.thang_neo()

        muc = [{"ma_loai_su_co": r["ma_loai_su_co"],
                "mo_ta": r.get("loai_su_co_decs"),
                "so_luong": r.get("so_luong") or 0} for r in rows]
        tong = sum(m["so_luong"] for m in muc)
        nang = next((m["so_luong"] for m in muc if m["ma_loai_su_co"] == NC_NANG), 0)
        near = next((m["so_luong"] for m in muc if m["ma_loai_su_co"] == NC_NEAR_MISS), 0)

        phan = [" · ".join(f"{m['ma_loai_su_co']}: {m['so_luong']}" for m in muc)]
        if near:
            # Near-miss là ca ĐÃ ĐƯỢC CHẶN — nói rõ để con số tổng không bị đọc
            # thành "18 người bệnh bị hại".
            phan.append(f"{near} near-miss đã chặn kịp")
        if thang:
            phan.append(f"tháng {thang[5:]}/{thang[:4]}")
        return {**card, "value": tong,
                # Chỉ NC3 mới bật cảnh báo — xem docstring đầu file về lý do không
                # tô đỏ theo tổng số sự cố.
                "status": "warning" if nang else "info",
                "trend": " · ".join(phan),
                "breakdown": muc, "thang": thang}

    # ── Card 3: HAI Rate ─────────────────────────────────────────────────────
    def _card_hai(self) -> dict:
        card = {"label": "HAI Rate", "value": 0, "unit": f"/{HAI_HE_SO} ngày-nguy cơ",
                "status": "info"}
        rows = self.repo.hai_hai_ky()
        if rows is None:
            return {**card, "trend": CHUA_DOC_DUOC}
        if not rows:
            return {**card, "trend": CHUA_CO_DU_LIEU}

        nay = rows[0]
        ty = self._ty_le(nay)
        if ty is None:
            return {**card, "trend": "kỳ mới nhất không có mẫu số nào"}

        phan = []
        truoc = self._ty_le(rows[1]) if len(rows) > 1 else None
        if truoc is not None:
            lech = ty - truoc
            # CHIỀU TỐT LÀ GIẢM: mũi tên xuống là tin MỪNG. Dùng chung quy ước mũi
            # tên với card điểm chất lượng (▲ = tăng) thì đọc ngược hoàn toàn, nên
            # nói bằng CHỮ thay vì bằng mũi tên.
            phan.append(f"{'tăng' if lech > 0 else ('giảm' if lech < 0 else 'không đổi')} "
                        f"{abs(lech):.2f} so với {rows[1]['ten_ky'] or rows[1]['ma_ky']}")
        phan.append(f"{nay['tu_so']} ca / {nay['mau_so']} ngày-nguy cơ")
        phan.append(f"ngưỡng WHO < {HAI_NGUONG_TONG_HOP:g}")
        phan.append(nay["ten_ky"] or nay["ma_ky"])
        return {**card, "value": ty,
                "status": "success" if ty < HAI_NGUONG_TONG_HOP else "critical",
                "trend": " · ".join(phan),
                "tu_so": nay["tu_so"], "mau_so": nay["mau_so"], "ma_ky": nay["ma_ky"]}

    @staticmethod
    def _ty_le(row: dict | None) -> float | None:
        """Tỷ lệ gộp = TỔNG tử / TỔNG mẫu × hệ số. None khi mẫu số rỗng.

        Tính ở đây chứ không trong SQL để chỗ chia cho 0 nằm ở một nơi duy nhất —
        và để không ai vô tình viết `avg(ty_le)` cho nhanh.
        """
        if not row or not row.get("mau_so"):
            return None
        return round(row["tu_so"] / row["mau_so"] * HAI_HE_SO, 2)
