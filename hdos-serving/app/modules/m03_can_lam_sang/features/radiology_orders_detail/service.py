"""Business logic /radiology/orders-detail — drill-down 3 card CĐHA.

Theo spec M03, bấm vào mỗi card CĐHA sẽ ra một danh sách chi tiết:

  "Chỉ định CĐHA" → mọi ca chỉ định trong ngày: Thời gian chỉ định · Tên bệnh nhân ·
      Nhóm DV CĐHA · Mã DV · Tên DV · Trạng thái.
  "TAT CT thường" → ca CT đã trả kết quả trong ngày, kèm TAT từng ca.
  "Hàng chờ CT"   → ca CT đã chỉ định chưa chụp, kèm thời gian đã chờ.

Cả ba dùng chung bộ lọc: theo ngày (mặc định ngày hiện tại) · Nhóm DV CĐHA ·
Trạng thái CLS.

MẶC ĐỊNH NGÀY = NGÀY BÁO CÁO, KHÔNG PHẢI `current_date`. Spec viết cho HIS bắn
realtime; luồng ingest của ta nạp theo lô nên hôm nay có thể chưa có dòng nào, và
mặc định cứng vào hôm nay sẽ ra drawer rỗng trong khi card vẫn hiện số > 0 — người
dùng không có cách nào đoán ra là do chưa nạp hay do hết việc. Ngày báo cáo = ngày
chỉ định mới nhất có dữ liệu; khi ingest chạy đều thì nó CHÍNH LÀ hôm nay và khớp
spec. Backend trả ngày đã dùng về trong `ngay` để FE hiện đúng trên DatePicker.

HAI CARD CT KHOÁ CỨNG MODALITY. Spec liệt kê "Nhóm DV CĐHA" trong bộ lọc của cả ba
drawer, nhưng card "TAT CT thường" và "Hàng chờ CT" theo định nghĩa chỉ tính CT —
cho lọc sang MRI ở đó thì hoặc drawer lệch card, hoặc ra bảng rỗng. Nên trả
`nhom_co_dinh='CT'` để FE khoá ô chọn lại và nói rõ vì sao, thay vì lặng lẽ bỏ qua
bộ lọc người dùng vừa bấm.

Lọc nhóm/trạng thái chạy trong Python chứ không nối vào SQL: input là chuỗi người
dùng chọn, và các tập này nhỏ (một ngày làm việc, hoặc hàng chờ hiện tại). Riêng
NGÀY thì nối vào SQL nên phải kiểm định dạng trước — cùng quy ước `/lab/tat-detail`.
"""

import re
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from functools import partial
from zoneinfo import ZoneInfo

from app.shared.song_song import nap_truoc
from app.shared.trino_client import TRINO_TIMEZONE

from . import schemas
from .repository import RadiologyOrdersDetailRepository

# Ngày là thứ DUY NHẤT phải nối vào SQL, nên chỉ nhận đúng YYYY-MM-DD rồi mới cho
# xuống repo. Sai định dạng → bỏ qua, dùng ngày báo cáo (không ném lỗi 500 vào mặt
# người dùng vì một tham số hiển thị).
NGAY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

PLACEHOLDER = "—"
# Ca có modality ngoài danh mục vẫn phải hiện — card cũng gom vào 'Khác', không loại.
NHOM_KHAC = "Khác"
TRANG_THAI_KHONG_RO = "Không rõ trạng thái"


class RadiologyOrdersDetailService:
    def __init__(self, repo: RadiologyOrdersDetailRepository):
        self.repo = repo

    def orders_detail(
        self,
        loai: str = schemas.LOAI_CHI_DINH,
        ngay: str | None = None,
        nhom: str | None = None,
        trang_thai: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict:
        if loai not in schemas.LOAI_HOP_LE:
            loai = schemas.LOAI_CHI_DINH

        # `ngay_xem` tính TRƯỚC khi hỏi Trino: nó chỉ dựa vào tham số URL, không
        # dựa vào ngày báo cáo. Nhờ vậy biết luôn nhánh nào sẽ chạy và ghép được
        # câu của nhánh đó vào cùng lượt song song với `ngay_bao_cao` — hai câu
        # này vốn không liên quan gì nhau nhưng trước đây chạy nối đuôi.
        ngay_xem = (ngay or "").strip()[:10]
        if ngay_xem and not NGAY_RE.match(ngay_xem):
            ngay_xem = ""

        if loai == schemas.LOAI_HANG_CHO_CT:
            cua_nhanh = self.repo.hang_cho_ct_chi_tiet          # không tham số
        elif loai == schemas.LOAI_TAT_CT:
            cua_nhanh = partial(self.repo.tat_ct_tung_ca, ngay_xem or None)
        else:
            cua_nhanh = partial(self.repo.chi_dinh_trong_ngay, ngay_xem or None)
        nap_truoc(partial(self.repo.ngay_bao_cao, "fact_cdha"), cua_nhanh)

        ngay_bao_cao = self.repo.ngay_bao_cao("fact_cdha")

        if loai == schemas.LOAI_HANG_CHO_CT:
            return self._hang_cho(ngay_xem, nhom, trang_thai, page, page_size, ngay_bao_cao)
        if loai == schemas.LOAI_TAT_CT:
            return self._tat_ct(ngay_xem, nhom, trang_thai, page, page_size, ngay_bao_cao)
        return self._chi_dinh(ngay_xem, nhom, trang_thai, page, page_size, ngay_bao_cao)

    # ── Card "Chỉ định CĐHA" ─────────────────────────────────────────────────

    def _chi_dinh(self, ngay, nhom, trang_thai, page, page_size, ngay_bao_cao) -> dict:
        rows = self.repo.chi_dinh_trong_ngay(ngay or None)
        if rows is None:
            return self._page([], schemas.LOAI_CHI_DINH, page, page_size,
                              ngay or ngay_bao_cao, ngay_bao_cao, [], [])

        rows = [self._row(r) for r in rows]
        # Ngày thực sự đang xem: repo tự dùng ngày báo cáo khi không truyền, nên lấy
        # lại từ chính dòng trả về để DatePicker hiện đúng.
        ngay_hien = ngay or (rows[0]["_ngay_moc"] if rows else ngay_bao_cao)

        # Danh mục dropdown lấy từ tập CỦA NGÀY ĐÓ, TRƯỚC khi lọc — mọi lựa chọn hiện
        # ra đều chắc chắn còn dòng để xem.
        nhom_options = sorted({r["ten_nhom_dv_cdha"] for r in rows})
        trang_thai_options = sorted({r["ten_trang_thai"] for r in rows})
        # = con số trên card. Tính trước bộ lọc, xem ghi chú ở schemas.
        tong_trong_ngay = len(rows)

        rows = self._loc(rows, nhom, trang_thai)
        return self._page(rows, schemas.LOAI_CHI_DINH, page, page_size,
                          ngay_hien, ngay_bao_cao, nhom_options, trang_thai_options,
                          tong_trong_ngay=tong_trong_ngay)

    # ── Card "TAT CT thường" ─────────────────────────────────────────────────

    def _tat_ct(self, ngay, nhom, trang_thai, page, page_size, ngay_bao_cao) -> dict:
        rows = self.repo.tat_ct_tung_ca(ngay or None)
        if rows is None:
            return self._page([], schemas.LOAI_TAT_CT, page, page_size,
                              ngay or ngay_bao_cao, ngay_bao_cao, [], [],
                              nhom_co_dinh=self._CT)

        rows = [self._row(r) for r in rows]
        # `ngay_moc` ở truy vấn này là ngày TRẢ KẾT QUẢ — cột card lọc theo.
        ngay_hien = ngay or (rows[0]["_ngay_moc"] if rows else ngay_bao_cao)

        trang_thai_options = sorted({r["ten_trang_thai"] for r in rows})
        # Hai con số này = đúng "65 phút" và "9 ca" trên card. Tính TRƯỚC bộ lọc.
        tong_trong_ngay = len(rows)
        tat_trung_binh = self._trung_binh(
            [r["tat_phut"] for r in rows if r["tat_phut"] is not None])

        rows = self._loc(rows, None, trang_thai)  # nhóm khoá cứng CT, không lọc lại
        return self._page(rows, schemas.LOAI_TAT_CT, page, page_size,
                          ngay_hien, ngay_bao_cao, [self._CT], trang_thai_options,
                          tong_trong_ngay=tong_trong_ngay,
                          tat_trung_binh=tat_trung_binh,
                          nhom_co_dinh=self._CT)

    # ── Card "Hàng chờ CT" ───────────────────────────────────────────────────

    def _hang_cho(self, ngay, nhom, trang_thai, page, page_size, ngay_bao_cao) -> dict:
        rows = self.repo.hang_cho_ct_chi_tiet()
        if rows is None:
            return self._page([], schemas.LOAI_HANG_CHO_CT, page, page_size,
                              ngay or ngay_bao_cao, ngay_bao_cao, [], [],
                              nhom_co_dinh=self._CT)

        bay_gio = self._bay_gio()
        rows = [self._row(r, bay_gio) for r in rows]
        # Tổng tồn ở MỌI ngày = đúng con số card. Không lọc gì cả, xem ghi chú schemas.
        tong_hang_cho = len(rows)

        ngay_hien = ngay or ngay_bao_cao
        trong_ngay = [r for r in rows if r["_ngay_moc"] == ngay_hien] if ngay_hien else rows

        trang_thai_options = sorted({r["ten_trang_thai"] for r in trong_ngay})

        ket_qua = self._loc(trong_ngay, None, trang_thai)
        return self._page(ket_qua, schemas.LOAI_HANG_CHO_CT, page, page_size,
                          ngay_hien, ngay_bao_cao, [self._CT], trang_thai_options,
                          tong_trong_ngay=len(trong_ngay),
                          tong_hang_cho=tong_hang_cho,
                          nhom_co_dinh=self._CT)

    # ── Dùng chung ───────────────────────────────────────────────────────────

    _CT = "CT"

    @staticmethod
    def _loc(rows: list[dict], nhom: str | None, trang_thai: str | None) -> list[dict]:
        """Lọc theo lựa chọn người dùng. So sánh không phân biệt hoa/thường vì giá
        trị đi vòng qua URL rồi quay lại."""
        if nhom:
            want = nhom.strip().lower()
            rows = [r for r in rows if r["ten_nhom_dv_cdha"].lower() == want]
        if trang_thai:
            want = trang_thai.strip().lower()
            rows = [r for r in rows if r["ten_trang_thai"].lower() == want]
        return rows

    @staticmethod
    def _bay_gio() -> datetime | None:
        """"Bây giờ" theo GIỜ BỆNH VIỆN, dạng naive — để trừ được với mốc trong kho.

        Cột `t_*` của silver là timestamp KHÔNG kèm zone, mang giá trị giờ địa
        phương. Lấy `datetime.now()` trơn thì con số phụ thuộc TZ của container:
        container chạy UTC sẽ ra thời gian chờ ÂM 7 tiếng. Nên neo vào đúng múi giờ
        session Trino đang dùng (`TRINO_TIMEZONE`), rồi bỏ tzinfo đi cho cùng hệ quy
        chiếu với dữ liệu.
        """
        try:
            return datetime.now(ZoneInfo(TRINO_TIMEZONE)).replace(tzinfo=None)
        except Exception:      # tên múi giờ lạ / thiếu tzdata trong image
            return None

    @classmethod
    def _row(cls, r: dict, bay_gio: datetime | None = None) -> dict:
        """Chuẩn hoá một dòng repo.

        NULL của danh mục thành nhãn nói rõ là "không tra được", chứ không đoán bừa
        một giá trị hợp lý — dòng như vậy chính là dấu hiệu danh mục đang thiếu,
        đừng che nó đi.
        """
        tat = r.get("tat_phut")
        chuan = r.get("tat_tieu_chuan_phut")
        return {
            "id": r["id"],
            "accession_number": r.get("accession_number"),
            "ma_benh_nhan": r.get("ma_benh_nhan") or PLACEHOLDER,
            "ten_benh_nhan": r.get("ten_benh_nhan") or r.get("ma_benh_nhan") or PLACEHOLDER,
            "ten_nhom_dv_cdha": r.get("ten_nhom_dv_cdha") or NHOM_KHAC,
            "ma_dv_cdha": r.get("ma_dv_cdha") or PLACEHOLDER,
            "ten_dv_cdha": r.get("ten_dv_cdha") or PLACEHOLDER,
            "ten_trang_thai": r.get("ten_trang_thai") or TRANG_THAI_KHONG_RO,
            "t_chi_dinh": r.get("t_chi_dinh"),
            "t_thuc_hien": r.get("t_thuc_hien"),
            "t_tra_kq": r.get("t_tra_kq"),
            "tat_phut": tat,
            "tat_tieu_chuan_phut": chuan,
            # Chưa trả kết quả (tat None) hoặc dịch vụ chưa có chuẩn ⇒ không có
            # "đạt/không đạt". Để None chứ đừng lấy 0 làm chuẩn: mọi ca sẽ thành
            # quá chuẩn và cột đánh giá mất hết ý nghĩa.
            "chenh_lech": None if (tat is None or chuan is None) else tat - chuan,
            "qua_chuan": None if (tat is None or chuan is None) else tat > chuan,
            "cho_phut": cls._da_cho(r.get("t_chi_dinh"), bay_gio),
            # Ngày để service lọc/hiện; không nằm trong response model nên bị cắt
            # trước khi trả về (ApiModel giữ extra, nên phải bỏ tay — xem `_page`).
            "_ngay_moc": r.get("ngay_moc"),
        }

    @staticmethod
    def _da_cho(t_chi_dinh: str | None, bay_gio: datetime | None) -> int | None:
        """Số phút ca đã nằm chờ. None khi không tính được — KHÔNG trả 0.

        Chỉ có nghĩa ở bảng hàng chờ nên `bay_gio` là None ở hai loại kia và hàm trả
        None luôn. Kẹp sàn 0: mốc chỉ định nằm ở tương lai (lệch đồng hồ giữa HIS và
        server, hoặc dữ liệu seed) thì "đã chờ -30 phút" là vô nghĩa, 0 đọc được.
        """
        if bay_gio is None or not t_chi_dinh:
            return None
        try:
            moc = datetime.fromisoformat(t_chi_dinh)
        except ValueError:
            return None
        if moc.tzinfo is not None:
            moc = moc.replace(tzinfo=None)
        return max(0, int((bay_gio - moc).total_seconds() // 60))

    @staticmethod
    def _trung_binh(values: list[int]) -> int | None:
        """Trung bình, làm tròn NỬA LÊN cho khớp `round()` của Trino.

        `round()` của Python làm tròn về số chẵn (banker's rounding): 64.5 ra 64
        trong khi Trino — thứ tính con số trên card — ra 65. Lệch 1 phút giữa card
        và drawer là đủ để người dùng nghi ngờ cả hai.
        """
        if not values:
            return None
        tb = Decimal(sum(values)) / Decimal(len(values))
        return int(tb.quantize(Decimal("1"), rounding=ROUND_HALF_UP))

    @staticmethod
    def _page(rows, loai, page, page_size, ngay, ngay_bao_cao,
              nhom_options, trang_thai_options, *,
              tong_trong_ngay: int = 0,
              tong_hang_cho: int | None = None,
              tat_trung_binh: int | None = None,
              nhom_co_dinh: str | None = None) -> dict:
        total = len(rows)
        start = (page - 1) * page_size
        items = rows[start:start + page_size]
        return {
            # `_ngay_moc` là cột làm việc nội bộ. `ApiModel` để extra="allow" nên
            # không bỏ tay ở đây thì nó lọt thẳng ra JSON.
            "items": [{k: v for k, v in r.items() if not k.startswith("_")} for r in items],
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": (total + page_size - 1) // page_size if total else 0,
            "loai": loai,
            "tong_trong_ngay": tong_trong_ngay,
            "tong_hang_cho": tong_hang_cho,
            "tat_trung_binh": tat_trung_binh,
            # Đếm trên tập ĐANG HIỆN (sau lọc), khác 3 con số khớp-card ở trên: đây
            # trả lời "trong những dòng tôi đang nhìn, bao nhiêu ca quá chuẩn".
            "so_ca_qua_chuan": sum(1 for r in rows if r.get("qua_chuan")),
            "ngay": ngay,
            "ngay_bao_cao": ngay_bao_cao,
            "nhom_options": nhom_options,
            "trang_thai_options": trang_thai_options,
            "nhom_co_dinh": nhom_co_dinh,
        }
