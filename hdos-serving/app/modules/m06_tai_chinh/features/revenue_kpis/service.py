"""Business logic /kpis — 4 card của tab Doanh thu realtime.

    [0] Doanh thu hôm nay          · % kế hoạch NGÀY (suy từ kế hoạch tháng)
    [1] Doanh thu tháng hiện tại   · % kế hoạch THÁNG
    [2] Sai lệch RPA phát hiện     · khoa lệch nhiều nhất trong ngày đối soát
    [3] Đối soát BHYT              · tỷ lệ hồ sơ được chấp nhận + xu hướng tháng

BỐN CARD, BA MỐC NEO KHÁC NHAU — và đó là lý do mỗi card mang nhãn mốc riêng
trong `trend` thay vì một nhãn chung ở đầu trang:
    card 0, 1 → HÔM NAY (`current_date` — cùng mốc với Executive Dashboard)
    card 2    → NGÀY ĐỐI SOÁT mới nhất của RPA
    card 3    → THÁNG mới nhất có hồ sơ được BHXH trả kết quả
Thu ngân chạy realtime, RPA quét theo mẻ, BHXH trả lời theo tuần. Gộp thành một
nhãn "hôm nay" là hứa một điều không đúng.

CARD 0 VÀ 1 NÓI "HÔM NAY" THÌ PHẢI LÀ HÔM NAY. Trước đây hai card này neo theo
ngày mới nhất có phiếu thu, nên hôm nào ingest chưa chạy là chúng hiện số của
ngày cũ dưới cái nhãn "Doanh thu hôm nay" — trong khi tile cùng tên trên Executive
Dashboard hiện 0. Nay cả hai màn cùng hỏi `current_date`: chưa nạp thì card ra 0
kèm chữ "chưa có phiếu thu nào", đó là tín hiệu ingest chưa chạy chứ không phải
lỗi hiển thị. Chi tiết ở `common/repository.py: ngay_bao_cao()`.

TÊN CARD 3 KHÔNG DÙNG CHỮ "TỰ ĐỘNG" như spec. Spec đặt tên "ĐỐI SOÁT BHYT TỰ
ĐỘNG" nhưng chính cột ghi chú của spec đã cảnh báo: phần đối soát với cơ quan bảo
hiểm là THỦ CÔNG (Phòng Kế toán nhập kết quả), chỉ phần rà soát nội bộ mới do RPA
chạy. Giữ chữ "tự động" trên nhãn là hứa một mức tự động hoá chưa có; con số thì
vẫn đúng như spec định nghĩa.
"""

from ...common.repository import MUC_TIEU_DENIAL
from app.shared.song_song import nap_truoc
from app.shared.tien import nhan_tien, tien
from ..kpi_detail.repository import (
    CARD_DOI_SOAT,
    CARD_DT_NGAY,
    CARD_DT_THANG,
    CARD_RPA,
)
from .repository import RevenueKpisRepository

CHUA_DOC_DUOC = "chưa đọc được kho dữ liệu"
# Card doanh thu neo theo HÔM NAY: rỗng nghĩa là hôm nay chưa có phiếu thu nào,
# chứ không phải "kho dữ liệu trống". Nói đúng chuyện đó để người dùng đọc ra
# "ingest chưa chạy / chưa ai thu tiền" thay vì nghi hệ thống hỏng.
CHUA_CO_DU_LIEU = "hôm nay chưa có phiếu thu nào"
CHUA_CO_DU_LIEU_THANG = "tháng này chưa có phiếu thu nào"
CHUA_CO_KE_HOACH = "chưa nhập kế hoạch"

# Ngưỡng tô màu của hai card "% kế hoạch". Dưới 70% là đỏ — không phải con số của
# spec (spec chỉ hiện tỷ lệ, không nói ngưỡng), mà là quy ước hiển thị đặt ở MỘT
# chỗ để hai card không tô màu theo hai thang.
KH_DAT, KH_CANH_BAO = 90.0, 70.0
# Tỷ lệ hồ sơ được chấp nhận: dưới ngưỡng này là báo động. Suy từ mục tiêu denial
# rate < 5% của spec — hai con số phải là một, nếu không card "đối soát" báo xanh
# trong khi card "denial rate" ở tab bên cạnh báo đỏ trên cùng một tập hồ sơ.
CHAP_NHAN_DAT = 100.0 - MUC_TIEU_DENIAL


class RevenueKpisService:
    def __init__(self, repo: RevenueKpisRepository):
        self.repo = repo

    def kpis(self) -> list[dict]:
        # HAI ĐỢT, không phải một: 4 card này có DÂY CHUYỀN phụ thuộc chứ không
        # độc lập hết như các màn KPI khác. Ngày báo cáo và ngày đối soát phải có
        # trước thì mới biết hỏi doanh thu / rủi ro của ngày nào.
        #
        #   đợt 1  ngay_bao_cao · ngay_doi_soat_moi · doi_soat_hai_thang
        #   đợt 2  doanh_thu_ngay_va_thang(ngay) · ke_hoach_thang(tháng của ngay)
        #          · rui_ro_theo_khoa(ngay_doi_soat)
        #
        # Xếp thành 2 đợt song song thay vì 6 câu nối đuôi: độ trễ tụt về "câu lâu
        # nhất đợt 1 + câu lâu nhất đợt 2".
        nap_truoc(
            self.repo.ngay_bao_cao,
            self.repo.ngay_doi_soat_moi,
            self.repo.doi_soat_hai_thang,
        )

        ngay = self.repo.ngay_bao_cao()
        ngay_doi_soat = self.repo.ngay_doi_soat_moi()

        dot_hai = []
        if ngay:
            dot_hai.append(lambda: self.repo.doanh_thu_ngay_va_thang(ngay))
            dot_hai.append(lambda: self.repo.ke_hoach_thang(self.repo.thang_cua(ngay)))
        if ngay_doi_soat:
            dot_hai.append(lambda: self.repo.rui_ro_theo_khoa(ngay_doi_soat))
        nap_truoc(*dot_hai)

        doanh_thu = self.repo.doanh_thu_ngay_va_thang(ngay) if ngay else None
        return [self._card_ngay(ngay, doanh_thu),
                self._card_thang(ngay, doanh_thu),
                self._card_rpa(),
                self._card_doi_soat()]

    # ── Card 0 & 1: doanh thu so với kế hoạch ────────────────────────────────
    def _card_ngay(self, ngay: int | None, dt: dict | None) -> dict:
        card = {"label": "Doanh thu hôm nay", "value": 0, "unit": "đ",
                "status": "info", "card": CARD_DT_NGAY}
        if ngay is None:
            return {**card, "trend": CHUA_DOC_DUOC}
        if not dt or dt.get("ngay") is None:
            return {**card, "trend": f"{self._nhan_ngay(ngay)} · {CHUA_CO_DU_LIEU}",
                    "so_tien": 0.0, "ngay": self._iso(ngay)}

        so_tien = float(dt["ngay"])
        gia_tri, don_vi = tien(so_tien)
        # KẾ HOẠCH NGÀY LÀ SỐ SUY RA, không phải số Phòng TCKT giao: mart chỉ có kế
        # hoạch cấp THÁNG (bẫy #4), nên chia đều cho số ngày trong tháng đúng như
        # spec ghi. Nói thẳng điều đó trên nhãn — người đọc cần biết mình đang so
        # với một con số ước lượng.
        kh_thang = self.repo.ke_hoach_thang(self.repo.thang_cua(ngay))
        phan = [self._nhan_ngay(ngay)]
        status = "info"
        if kh_thang:
            kh_ngay = kh_thang / self._so_ngay_thang(ngay)
            pct = so_tien / kh_ngay * 100
            status = self._mau_ke_hoach(pct)
            phan.insert(0, f"{pct:.1f}% kế hoạch ngày (chia đều từ kế hoạch tháng)")
        else:
            phan.append(CHUA_CO_KE_HOACH)
        phan.append(f"{dt.get('so_dong_ngay') or 0} dòng thu")
        return {**card, "value": gia_tri, "unit": don_vi, "status": status,
                "trend": " · ".join(phan), "so_tien": so_tien, "ngay": self._iso(ngay)}

    def _card_thang(self, ngay: int | None, dt: dict | None) -> dict:
        card = {"label": "Doanh thu tháng hiện tại", "value": 0, "unit": "đ",
                "status": "info", "card": CARD_DT_THANG}
        if ngay is None:
            return {**card, "trend": CHUA_DOC_DUOC}
        if not dt or dt.get("thang") is None:
            return {**card, "trend": f"{CHUA_CO_DU_LIEU_THANG} · "
                                     f"lũy kế tới {self._nhan_ngay(ngay)}",
                    "so_tien": 0.0,
                    "thang": f"{ngay // 10000}-{ngay // 100 % 100:02d}"}

        so_tien = float(dt["thang"])
        gia_tri, don_vi = tien(so_tien)
        thang = self.repo.thang_cua(ngay)
        kh = self.repo.ke_hoach_thang(thang)
        phan = []
        status = "info"
        if kh:
            pct = so_tien / kh * 100
            status = self._mau_ke_hoach(pct)
            phan.append(f"{pct:.1f}% kế hoạch tháng")
            phan.append(f"kế hoạch {nhan_tien(kh)}")
        else:
            phan.append(CHUA_CO_KE_HOACH)
        # LŨY KẾ TỚI NGÀY BÁO CÁO, không phải cả tháng — nói ra để không ai đọc con
        # số này như doanh thu của một tháng đã đóng sổ.
        phan.append(f"lũy kế tới {self._nhan_ngay(ngay)}")
        return {**card, "value": gia_tri, "unit": don_vi, "status": status,
                "trend": " · ".join(phan), "so_tien": so_tien,
                "thang": f"{thang // 100}-{thang % 100:02d}"}

    # ── Card 2: sai lệch RPA phát hiện ───────────────────────────────────────
    def _card_rpa(self) -> dict:
        card = {"label": "Sai lệch RPA phát hiện", "value": 0, "unit": "đ",
                "status": "info", "card": CARD_RPA}
        ngay = self.repo.ngay_doi_soat_moi()
        if ngay is None:
            return {**card, "trend": CHUA_DOC_DUOC}
        rows = self.repo.rui_ro_theo_khoa(ngay)
        if rows is None:
            return {**card, "trend": CHUA_DOC_DUOC}
        nhan_ngay = f"đối soát {ngay[8:10]}/{ngay[5:7]}"
        if not rows:
            # KHÔNG có hồ sơ lỗi là TIN TỐT, không phải lỗi hiển thị — nói rõ bằng
            # chữ thay vì để card 0 đồng trơ ra.
            return {**card, "status": "success",
                    "trend": f"không hồ sơ nào sai lệch · {nhan_ngay}",
                    "ngay_doi_soat": ngay, "theo_khoa": []}

        tong = sum(float(r["rui_ro"] or 0) for r in rows)
        gia_tri, don_vi = tien(tong)
        dan_dau = rows[0]
        phan = []
        lech = self._ty_le(dan_dau.get("rui_ro"), dan_dau.get("tong_chi"))
        if lech is not None:
            phan.append(f"{dan_dau['ten_phong_ban']} lệch {lech:.1f}%")
        phan.append(f"{sum(r['so_ho_so'] for r in rows)} hồ sơ / {len(rows)} khoa")
        phan.append(nhan_ngay)
        return {**card, "value": gia_tri, "unit": don_vi,
                # Có tiền rủi ro là phải xử lý trong ngày — luôn cảnh báo, không
                # phân bậc theo số tiền: một hồ sơ sai mã ICD 3,8 triệu bị bỏ qua
                # cũng mất y như mười hồ sơ nhỏ.
                "status": "critical",
                "trend": " · ".join(phan), "so_tien": tong,
                "ngay_doi_soat": ngay,
                "theo_khoa": [{"ma_phong_ban": r["ma_phong_ban"],
                               "ten_phong_ban": r["ten_phong_ban"],
                               "so_tien_rui_ro": float(r["rui_ro"] or 0),
                               "so_ho_so": r["so_ho_so"],
                               "ty_le_lech": self._ty_le(r.get("rui_ro"),
                                                         r.get("tong_chi"))}
                              for r in rows]}

    # ── Card 3: đối soát BHYT ────────────────────────────────────────────────
    def _card_doi_soat(self) -> dict:
        card = {"label": "Đối soát BHYT", "value": 0, "unit": "%", "status": "info",
                "card": CARD_DOI_SOAT}
        rows = self.repo.doi_soat_hai_thang()
        if rows is None:
            return {**card, "trend": CHUA_DOC_DUOC}
        if not rows:
            return {**card, "trend": "chưa hồ sơ nào có kết quả từ BHXH"}

        nay = rows[0]
        ty = round(nay["chap_nhan"] / nay["tong"] * 100, 1) if nay["tong"] else 0.0
        phan = []
        if len(rows) > 1 and rows[1]["tong"]:
            truoc = rows[1]["chap_nhan"] / rows[1]["tong"] * 100
            lech = ty - truoc
            mui = "▲" if lech > 0 else ("▼" if lech < 0 else "▬")
            phan.append(f"{mui} {abs(lech):.1f}% so với tháng {rows[1]['thang'][5:]}")
        else:
            # Nói thẳng là CHƯA SO ĐƯỢC. Để trống thì người đọc mặc định "không
            # đổi", tức suy ra một kết luận từ chỗ không có dữ liệu.
            phan.append("chưa có tháng trước để so")
        phan.append(f"{nay['chap_nhan']}/{nay['tong']} hồ sơ đã có kết quả")
        phan.append(f"tháng {nay['thang'][5:]}/{nay['thang'][:4]}")
        return {**card, "value": ty,
                "status": "success" if ty >= CHAP_NHAN_DAT else "warning",
                "trend": " · ".join(phan),
                "chap_nhan": nay["chap_nhan"], "tong": nay["tong"],
                "thang": nay["thang"]}

    # ── Tiện ích ─────────────────────────────────────────────────────────────
    @staticmethod
    def _ty_le(tu, mau) -> float | None:
        """Tỷ lệ %, None khi mẫu số rỗng. Tính ở Python để chỗ chia cho 0 nằm ở
        MỘT nơi duy nhất — và để không ai viết `avg(...)` cho nhanh."""
        if not mau:
            return None
        return round(float(tu or 0) / float(mau) * 100, 2)

    @staticmethod
    def _iso(ngay_key: int) -> str:
        s = str(ngay_key)
        return f"{s[:4]}-{s[4:6]}-{s[6:]}"

    @classmethod
    def _nhan_ngay(cls, ngay_key: int) -> str:
        s = str(ngay_key)
        return f"ngày {s[6:]}/{s[4:6]}"

    @staticmethod
    def _so_ngay_thang(ngay_key: int) -> int:
        import calendar
        return calendar.monthrange(ngay_key // 10000, ngay_key // 100 % 100)[1]

    @staticmethod
    def _mau_ke_hoach(pct: float) -> str:
        if pct >= KH_DAT:
            return "success"
        return "warning" if pct >= KH_CANH_BAO else "critical"
