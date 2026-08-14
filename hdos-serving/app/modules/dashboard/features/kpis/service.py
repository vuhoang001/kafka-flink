"""Business logic /kpis — 4 card KPI chính của Executive Dashboard.

Card theo spec 1–7, mỗi card một chỉ số chính + một sub chỉ số nằm ở dòng `trend`:

  0. "Lượt khám hôm nay" (1) · trend = tỷ lệ tăng so CÙNG THỜI ĐIỂM hôm qua (2)
  1. "Doanh thu"         (3) · trend = tỷ lệ % so kế hoạch ngày                (4)
  2. "BN nội trú"        (5) · trend = số bệnh nhân nhập viện trong ngày       (6)
  3. "BOR toàn viện"     (7) · trend = khoa căng nhất

CHỈ 4 CARD. Spec đánh Display = No cho "Cảnh báo active" (8) và "Xe 115 hoạt động"
(9), nên hai tile đó bị cắt khỏi dải KPI — dù `data.KPIS` vẫn còn phần mock của
chúng ở cuối và endpoint /alerts, /ems vẫn sống (xem `features/legacy`). Muốn hiện
lại thì đổi `data.KPIS[:4]` thành `data.KPIS` và bổ sung nguồn thật cho chúng.

THỨ TỰ CARD LÀ HỢP ĐỒNG với front-end (`toKpi` khớp theo `label`), nên đổi nhãn ở
đây thì phải soát lại phía FE — cùng cái bẫy `m02/features/kpis/service.py` ghi lại.

Số nào chưa đọc được thì card GIỮ NGUYÊN mock của `data.KPIS`, không về 0: dải KPI
là thứ đầu tiên người ta thấy, để 0 hết trông như hệ thống sập.

MỖI CARD TỰ KHAI NGUỒN qua trường `nguon` (silver · gold · mock — xem
`common/schemas.py`). Trước 14/08/2026 chỉ có nhãn `trend` làm việc đó, và nó
KHÔNG đủ: `trend` chỉ được viết lại trên đường THÀNH CÔNG, nên khi truy vấn hỏng
thì card giữ nguyên cả `value` LẪN `trend` của mock và không còn dấu vết nào. Hôm
bucket silver trên .66 bị xoá, dải KPI hiện "1.247 lượt khám hôm nay ▲ 12% so hôm
qua" — số bịa, nhãn bịa, đứng cạnh "Doanh thu 0" thật. `nguon` khởi tạo "mock" và
chỉ đổi khi số thật ghi đè, nên không có đường nào để mock đi qua mà im lặng.
"""

from app.shared import gold
from app.shared.song_song import nap_truoc
from app.shared.tien import TY, tien
from app.shared.trino_client import dmy

from ... import data
from ...common.schemas import NGUON_MOCK, NGUON_SILVER
from ...common.status import bor_status, growth_status, plan_status
from .repository import KpisRepository


class KpisService:
    def __init__(self, repo: KpisRepository):
        self.repo = repo

    def kpis(self) -> list[dict]:
        # 4 card = 5 truy vấn KHÔNG phụ thuộc nhau, nhưng bốn hàm `_…` dưới chạy
        # tuần tự nên độ trễ cộng dồn (1381ms, trong khi câu lâu nhất 427ms). Gọi
        # trước một lượt song song để chúng nằm sẵn trong cache — bốn hàm dưới giữ
        # NGUYÊN logic, chỉ khác là không còn phải chờ Trino. Xem `shared/song_song`.
        nap_truoc(
            self.repo.luot_kham,
            self.repo.doanh_thu,
            self.repo.ke_hoach_ngay,
            self.repo.noi_tru,
            self.repo.bed_occupancy,
        )

        # Khởi tạo "mock" cho CẢ BỐN — mỗi `_…` dưới chỉ đổi nhãn khi nó thật sự
        # ghi đè được số. Card nào không được đụng tới thì tự nó nói ra là mock.
        cards = [{**c, "nguon": NGUON_MOCK} for c in data.KPIS[:4]]
        self._luot_kham(cards)
        self._doanh_thu(cards)
        self._noi_tru(cards)
        self._bor(cards)
        return cards

    # ── Card 0: Lượt khám hôm nay (spec 1–2) ─────────────────────────────────
    def _luot_kham(self, cards: list[dict]) -> None:
        row = self.repo.luot_kham()
        if row is None:
            return
        hom_nay = int(row["hom_nay"] or 0)
        hom_qua = int(row["hom_qua"] or 0)

        if hom_qua:
            pct = (hom_nay - hom_qua) / hom_qua * 100
            trend = f"{'▲' if pct >= 0 else '▼'} {abs(pct):.0f}% so cùng giờ hôm qua"
        else:
            # Không có nền so sánh thì nói thẳng, đừng hiện "▲ 100%".
            trend, pct = "chưa có số cùng giờ hôm qua", None

        cards[0] = {**cards[0], "value": hom_nay, "trend": trend,
                    "status": growth_status(pct), "nguon": NGUON_SILVER}

    # ── Card 1: Doanh thu + tỷ lệ so kế hoạch ngày (spec 3–4) ────────────────
    def _doanh_thu(self, cards: list[dict]) -> None:
        """Nhãn của card PHỤ THUỘC NGUỒN, vì hai nguồn đo hai kỳ khác nhau.

        Chỉ nguồn `silver` là doanh thu HÔM NAY, mới so được với kế hoạch NGÀY (spec
        4). Nguồn `gold` là cộng dồn cả kỳ mart (xem `_gold_doanh_thu_ky`) — chia nó
        cho kế hoạch một ngày ra số vô nghĩa, nên đường đó KHÔNG hiện tỷ lệ kế hoạch,
        chỉ ghi rõ đang xem kỳ nào.
        """
        dt = self.repo.doanh_thu()
        if dt is None:
            # KHÔNG `return` TRỐNG — `cards` khởi tạo từ `data.KPIS` (mock), nên trả
            # sớm là để nguyên 2.840 triệu / "84% KH ngày" của mock đứng đó như số
            # thật. Trước 04/08/2026 nhánh này gần như không bao giờ chạy vì tầng
            # gold luôn đỡ được; tắt fallback (`GOLD_FALLBACK`) thì nó thành đường
            # đi thường xuyên và cái mock lộ ra ngay.
            #
            # Chưa có phiếu thu nào hôm nay là MỘT SỰ THẬT — hiện 0 và nói rõ, đúng
            # như card "Lượt khám hôm nay" vẫn làm.
            #
            # `nguon` = silver, KHÔNG phải mock: số 0 này là câu silver trả lời,
            # không phải hằng số trong `data.py`. Giới hạn đã biết — `query_or`
            # nuốt lỗi thành fallback (xem `shared/trino_client.py`), nên ở đây
            # "chưa có phiếu thu" và "Trino không đọc được" ra cùng một None. Cái
            # số 0 thì đằng nào cũng không lừa ai; muốn phân biệt hai trạng thái
            # đó phải sửa từ `query_or`, không phải ở đây.
            cards[1] = {**cards[1], "value": 0, "unit": "triệu",
                        "trend": "chưa có phiếu thu hôm nay", "status": "info",
                        "nguon": NGUON_SILVER}
            return

        # ĐƠN VỊ CỐ ĐỊNH "TRIỆU" — 03/08/2026, theo yêu cầu.
        #
        # Bản đầu ép về "tỷ" (`round(doanh_thu / 1e9, 2)`): đúng cho nguồn gold
        # (cộng dồn cả kỳ, 66 tỷ) nhưng với nguồn SILVER — doanh thu MỘT NGÀY của
        # bệnh viện 50 giường, cỡ mươi triệu — nó ra `0.01 tỷ` và người xem đọc
        # thành "hệ thống không chạy". Bản kế tiếp cho `tien()` chọn đơn vị theo
        # độ lớn, hết "0.0 tỷ" nhưng đẻ ra vấn đề khác: cùng màn hình lúc tỷ lúc
        # triệu lúc đồng, không so trực tiếp được.
        #
        # Nay `tien()` luôn trả "triệu" (xem `app/shared/tien.py`). Vẫn dùng CHUNG
        # helper đó với M06 để hai màn không hiện cùng một số theo hai kiểu.
        gia_tri, don_vi = tien(dt["doanh_thu"])

        if dt["nguon"] != "silver":
            # Cộng dồn cả kỳ: nói thẳng kỳ nào, không gán tone theo kế hoạch.
            ky = (f"kỳ dữ liệu {dmy(dt['tu'])}–{dmy(dt['den'])}"
                  if dt.get("tu") and dt.get("den") else "kỳ dữ liệu mart")
            cards[1] = {**cards[1], "value": gia_tri, "unit": don_vi,
                        "trend": ky, "status": "info", "nguon": dt["nguon"]}
            return

        ke_hoach = self.repo.ke_hoach_ngay()
        if ke_hoach:
            pct = dt["doanh_thu"] / ke_hoach * 100
            nhan_kh = f"{pct:.0f}% KH ngày"
        else:
            # Chưa có bảng kế hoạch → so với kế hoạch mock, và NÓI RÕ là mock.
            # Kế hoạch mock khai bằng TỶ nên phải quy đổi doanh thu về tỷ để chia,
            # không dùng `gia_tri` (đơn vị của nó đổi theo độ lớn).
            ke_hoach_mock = data.REVENUE_SUMMARY["plan_billion"]
            pct = (dt["doanh_thu"] / TY) / ke_hoach_mock * 100 if ke_hoach_mock else None
            nhan_kh = f"{pct:.0f}% KH ngày (KH mock)" if pct is not None else "chưa có kế hoạch"

        cards[1] = {**cards[1], "value": gia_tri, "unit": don_vi,
                    "trend": nhan_kh, "status": plan_status(pct),
                    "nguon": NGUON_SILVER}

    # ── Card 2: BN nội trú + số nhập viện trong ngày (spec 5–6) ──────────────
    def _noi_tru(self, cards: list[dict]) -> None:
        row = self.repo.noi_tru()
        if row is None:
            return
        dang_nam = int(row["dang_nam"] or 0)
        nhap = int(row["nhap_hom_nay"] or 0)
        cards[2] = {**cards[2], "value": dang_nam,
                    "trend": f"▲ {nhap} nhập viện hôm nay" if nhap else "chưa có ca nhập viện",
                    "status": "info", "nguon": NGUON_SILVER}

    # ── Card 3: BOR toàn viện (spec 7) ───────────────────────────────────────
    def _bor(self, cards: list[dict]) -> None:
        depts = gold.with_bor(self.repo.bed_occupancy())
        if not depts:
            return
        bor = gold.bor_toan_vien(depts)
        if bor is None:
            return
        cao = max(depts, key=lambda d: d["bor_pct"])
        cards[3] = {**cards[3], "value": bor, "unit": "%",
                    "trend": f"cao nhất {cao['name']} {cao['bor_pct']}%",
                    "status": bor_status(bor), "nguon": NGUON_SILVER}
