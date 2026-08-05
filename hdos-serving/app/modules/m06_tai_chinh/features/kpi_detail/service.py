"""Business logic /kpis/detail — bấm vào card KPI nào cũng ra danh sách đứng sau nó.

MỘT CỬA CHO CẢ BỐN CARD. Trước đây front-end phải nhớ card nào gọi endpoint nào
(`/revenue/detail` cho hai card doanh thu, `/billing-alerts` cho card RPA, và card
"Đối soát BHYT" thì KHÔNG có gì để mở). Endpoint này gom lại thành một hợp đồng:
truyền `card`, nhận về danh sách + con số của chính card đó.

    doanh_thu_ngay   → dòng phiếu thu của NGÀY BÁO CÁO      (uỷ quyền /revenue/detail)
    doanh_thu_thang  → dòng phiếu thu LŨY KẾ THÁNG          (uỷ quyền /revenue/detail)
    sai_lech_rpa     → hồ sơ RPA rà ra lỗi trong ngày đối soát (uỷ quyền /billing-alerts)
    doi_soat_bhyt    → hồ sơ ĐÃ CÓ KẾT QUẢ từ BHXH trong tháng   (MỚI)

UỶ QUYỀN, KHÔNG CHÉP. Ba card đầu đã có nghiệp vụ hoàn chỉnh phía sau nên service
này gọi lại chính service đó. Chép điều kiện lọc sang đây là tạo bản sao thứ hai
của cùng một phép đếm, và bản sao thì sớm muộn trôi — card báo 6, bảng ra 8 dòng.
Đổi lại, endpoint này KHÔNG thêm bộ lọc nào mà nghiệp vụ gốc không có.

`gia_tri_card` LẤY TỪ REPOSITORY CỦA CARD, không lấy từ tổng của danh sách. Đây là
điểm quan trọng nhất của thiết kế: nếu lấy `tong_hop.tong_tien` rồi gọi nó là "giá
trị card" thì hai số luôn bằng nhau **kể cả khi card thật sự sai** — tự chứng minh
mình đúng. Hỏi lại đúng câu mà card hỏi thì lệch (nếu có) hiện ra ngay trong cùng
một response.

HAI CARD ĐẦU LÀ TIỀN, HAI CARD SAU LÀ ĐẾM/TỶ LỆ — nên `don_vi_card` đi kèm để giao
diện không ghi "7.827.000 %".
"""

from fastapi import HTTPException

from app.shared import gold

from ..billing_alerts.repository import BillingAlertsRepository
from ..billing_alerts.service import BillingAlertsService
from ..revenue_detail.repository import RevenueDetailRepository
from ..revenue_detail.service import RevenueDetailService
from ..revenue_kpis.repository import RevenueKpisRepository
from .repository import (
    CARD_DOI_SOAT,
    CARD_DT_NGAY,
    CARD_DT_THANG,
    CARD_RPA,
    KQ_CHAP_NHAN,
    KQ_TU_CHOI,
    KpiDetailRepository,
)

NHAN = {
    CARD_DT_NGAY: "Doanh thu hôm nay",
    CARD_DT_THANG: "Doanh thu tháng hiện tại",
    CARD_RPA: "Sai lệch RPA phát hiện",
    CARD_DOI_SOAT: "Đối soát BHYT",
}
DON_VI = {CARD_DT_NGAY: "đ", CARD_DT_THANG: "đ", CARD_RPA: "đ", CARD_DOI_SOAT: "%"}

TRANG_MAC_DINH, TRANG_TRAN = 20, 200
CHUA_DOC_DUOC = "chưa đọc được kho dữ liệu"


class KpiDetailService:
    def __init__(self, repo: KpiDetailRepository):
        self.repo = repo
        # Dựng lại repository của các nghiệp vụ gốc từ CÙNG `db` và CÙNG bộ nguồn
        # — chúng phải đọc đúng kho mà card đang đọc, không phải một kho khác.
        db, src = repo.db, repo.sources
        self._doanh_thu = RevenueDetailService(RevenueDetailRepository(db, src))
        self._rpa = BillingAlertsService(BillingAlertsRepository(db, src))
        self._card = RevenueKpisRepository(db, src)

    def detail(self, card=None, ma_phong_ban=None, doi_tuong_key=None,
               loai_phieu=None, ket_qua=None, q=None, limit=None,
               offset=None) -> dict:
        ma = (card or CARD_DT_NGAY).strip().lower()
        if ma not in NHAN:
            # 400 chứ không lặng lẽ về mặc định: đây là tham số MÁY gọi máy (card
            # nào mở drawer nào), khác bộ lọc do người dùng bấm. Trả bừa danh sách
            # của card khác thì người xem tưởng card mình bấm có ngần ấy dòng.
            raise HTTPException(
                400, f"card phải là một trong {sorted(NHAN)} (nhận: {card!r})")

        n = gold.safe_limit(limit, default=TRANG_MAC_DINH, maximum=TRANG_TRAN)
        off = max(0, int(offset or 0))
        if ma in (CARD_DT_NGAY, CARD_DT_THANG):
            # Ô TÌM KIẾM CHỈ CÓ Ở HAI BẢNG HỒ SƠ. `/revenue/detail` không có tham
            # số `q`, và endpoint này KHÔNG tự thêm bộ lọc mà nghiệp vụ gốc không
            # có (xem docstring đầu file) — thêm ở đây là dựng một phép lọc thứ hai
            # ngoài tầm câu SQL của nghiệp vụ, rồi hai bên đếm khác nhau.
            return self._doanh_thu_detail(ma, doi_tuong_key, ma_phong_ban,
                                          loai_phieu, n, off)
        if ma == CARD_RPA:
            return self._rpa_detail(ma_phong_ban, q, n, off)
        return self._doi_soat_detail(ket_qua, ma_phong_ban, q, n, off)

    # ── Card 0 & 1: doanh thu ────────────────────────────────────────────────
    def _doanh_thu_detail(self, ma, doi_tuong_key, khoa, loai_phieu, n, off) -> dict:
        ky = "ngay" if ma == CARD_DT_NGAY else "thang"
        res = self._doanh_thu.detail(ky=ky, doi_tuong_key=doi_tuong_key,
                                     ma_phong_ban=khoa, loai_phieu=loai_phieu,
                                     chi_doanh_thu=True, limit=n, offset=off)
        # Hỏi LẠI đúng câu của card — xem docstring đầu file về lý do không lấy
        # `tong_hop.tong_tien` làm giá trị card.
        ngay = self._card.ngay_bao_cao()
        dt = self._card.doanh_thu_ngay_va_thang(ngay) if ngay else None
        gia_tri = (dt or {}).get("ngay" if ky == "ngay" else "thang")
        return self._bao(ma, res, phieu_thu=res.get("items") or [],
                         moc=res.get("den"), moc_label=res.get("nhan"),
                         gia_tri=float(gia_tri) if gia_tri is not None else None,
                         tong_hop=res.get("tong_hop") or {},
                         # Danh mục lọc đi thẳng từ nghiệp vụ gốc — `/revenue/detail`
                         # đã rút nó từ chính kỳ của card, không dựng lại ở đây.
                         tuy_chon=res.get("tuy_chon") or {},
                         loc={"ky": ky, "doi_tuong_key": res.get("doi_tuong_key"),
                              "ma_phong_ban": res.get("ma_phong_ban"),
                              "loai_phieu": res.get("loai_phieu")})

    # ── Card 2: sai lệch RPA ─────────────────────────────────────────────────
    def _rpa_detail(self, khoa, q, n, off) -> dict:
        res = self._rpa.alerts(ngay=None, ma_phong_ban=khoa, limit=n, offset=off, q=q)
        # Card cộng tiền rủi ro trên TOÀN ngày đối soát, không theo bộ lọc đang bật.
        # Truyền `q=None` ở lượt hỏi lại: bỏ sót nó thì con số "giá trị card" tụt
        # theo từ khoá người dùng vừa gõ, và mất luôn tác dụng đối chiếu.
        toan_ngay = (self._rpa.alerts(ngay=res.get("ngay"), ma_phong_ban=None,
                                      limit=1, offset=0)
                     if (khoa or q) else res)
        return self._bao(CARD_RPA, res, ho_so=res.get("items") or [],
                         moc=res.get("ngay"), moc_label=res.get("nhan"),
                         gia_tri=toan_ngay.get("tong_rui_ro"),
                         tong_hop={"tong_rui_ro": res.get("tong_rui_ro"),
                                   "tong_rui_ro_nhan": res.get("tong_rui_ro_nhan"),
                                   "so_khoa": res.get("so_khoa")},
                         # `/billing-alerts` đã trả sẵn danh mục khoa CÓ cảnh báo
                         # trong ngày đối soát — dùng lại, không hỏi thêm câu nào.
                         tuy_chon={"khoa": res.get("khoa") or []},
                         loc={"ma_phong_ban": res.get("ma_phong_ban"),
                              "q": res.get("q")})

    # ── Card 3: đối soát BHYT (nghiệp vụ MỚI) ────────────────────────────────
    def _doi_soat_detail(self, ket_qua, khoa, q, n, off) -> dict:
        kq = ket_qua if ket_qua in (KQ_CHAP_NHAN, KQ_TU_CHOI) else None
        k = gold.safe_str(khoa) if khoa else None
        # `safe_str` nhân đôi nháy đơn — bắt buộc, `q` là chữ người dùng gõ và được
        # ghép thẳng vào literal SQL. Cắt khoảng trắng trước khi kiểm rỗng: gõ vài
        # dấu cách là một chuỗi "có nội dung" theo `if q`, và `LIKE '%   %'` im lặng
        # cắt sạch bảng. Cùng cách làm với `/billing-alerts`.
        # Giữ CẢ HAI dạng: bản đã escape để ghép vào SQL, bản thô để trả lại cho
        # giao diện. Echo bản escape thì ô tìm kiếm hiện `O''Brien` sau mỗi lần gõ.
        tim_raw = q.strip() if q and q.strip() else None
        tim = gold.safe_str(tim_raw) if tim_raw else None
        thang = self.repo.thang_ket_qua_moi()
        rows = self.repo.danh_sach(thang, kq, k, n, off, tim)
        tong = self.repo.tong_hop(thang, kq, k, tim)
        # Giá trị card = tỷ lệ chấp nhận trên TOÀN tháng, không theo bộ lọc phụ:
        # card nằm ngoài drawer nên nó không biết người dùng đang lọc gì.
        toan_thang = (self.repo.tong_hop(thang, None, None)
                      if (kq or k or tim) else tong)
        khoa_options = self.repo.khoa_co_ket_qua(thang) or []

        if rows is None:
            return self._bao(CARD_DOI_SOAT, {}, moc=thang, moc_label=CHUA_DOC_DUOC,
                             gia_tri=None, tong_hop={}, tuy_chon={"khoa": []},
                             loc={}, limit=n, offset=off)
        return self._bao(
            CARD_DOI_SOAT, {}, ho_so=[self._row(r) for r in rows],
            total=(tong or {}).get("tong") or 0, limit=n, offset=off,
            moc=thang,
            moc_label=(f"tháng {thang[5:]}/{thang[:4]}" if thang
                       else "chưa hồ sơ nào có kết quả từ BHXH"),
            gia_tri=self._ty_le(toan_thang),
            tong_hop={"tong": (tong or {}).get("tong") or 0,
                      "chap_nhan": (tong or {}).get("chap_nhan") or 0,
                      "tu_choi": (tong or {}).get("tu_choi") or 0,
                      # Tỷ lệ tính lại trên CHÍNH tập đang xem — khác `gia_tri_card`
                      # khi có bộ lọc phụ, và đó là chủ ý.
                      "ty_le_chap_nhan": self._ty_le(tong),
                      "tong_de_nghi": float((tong or {}).get("tong_de_nghi") or 0),
                      "ngay_cho_tb": (float(tong["ngay_cho_tb"])
                                      if tong and tong.get("ngay_cho_tb") is not None
                                      else None)},
            # `ket_qua` là DANH MỤC ĐÓNG hai giá trị, đếm sẵn ở đây thay vì để
            # front-end hardcode: nhãn "Từ chối (1)" nói ngay có gì để xem, và
            # nhãn tiếng Việt chỉ tồn tại ở MỘT chỗ.
            tuy_chon={
                "khoa": khoa_options,
                "ket_qua": [
                    {"ma": KQ_CHAP_NHAN, "ten": "Được chấp nhận",
                     "so_ho_so": (toan_thang or {}).get("chap_nhan") or 0},
                    {"ma": KQ_TU_CHOI, "ten": "Bị từ chối",
                     "so_ho_so": (toan_thang or {}).get("tu_choi") or 0},
                ],
            },
            loc={"ket_qua": kq, "ma_phong_ban": k, "q": tim_raw})

    # ── Tiện ích ─────────────────────────────────────────────────────────────
    @staticmethod
    def _ty_le(tong: dict | None) -> float | None:
        """% hồ sơ được chấp nhận. None khi chưa hồ sơ nào có kết quả — 0% là một
        khẳng định về chất lượng hồ sơ, None là "chưa có gì để chia"."""
        if not tong or not tong.get("tong"):
            return None
        return round(tong["chap_nhan"] / tong["tong"] * 100, 1)

    @staticmethod
    def _row(r: dict) -> dict:
        """Một dòng hồ sơ — CÙNG bộ trường với `/billing-alerts` và
        `/insurance-claims` (model `HoSoBhytRow` chia sẻ), để ba bảng của màn Tài
        chính không hiện ba tập cột khác nhau cho cùng một bản ghi."""
        def iso(v):
            return None if v is None else str(v).replace(" ", "T")[:19]

        def f(v):
            return None if v is None else float(v)

        return {
            "ma_ho_so": r["ma_ho_so"],
            "ma_benh_nhan": r.get("ma_benh_nhan"),
            "ten_benh_nhan": r.get("ten_benh_nhan"),
            "ma_phong_ban": r.get("ma_phong_ban"),
            "ten_phong_ban": r.get("ten_phong_ban"),
            "ma_benh_chinh": r.get("ma_benh_chinh"),
            "ten_benh_chinh": r.get("ten_benh_chinh"),
            "tong_chi": f(r.get("tong_chi")),
            "bhxh_de_nghi_tt": f(r.get("bhxh_de_nghi_tt")),
            "bn_tu_tra": f(r.get("bn_tu_tra")),
            "kq_ra_soat": r.get("kq_ra_soat"),
            "so_tien_rui_ro": f(r.get("so_tien_rui_ro")),
            "loi_rpa": r.get("loi_rpa"),
            "de_xuat": r.get("de_xuat"),
            "lan_nop_dau": None if r.get("lan_nop_dau") is None else bool(r["lan_nop_dau"]),
            "trang_thai": r.get("trang_thai_hien_tai"),
            "trang_thai_label": r.get("mo_ta_trang_thai"),
            "time_doi_soat": iso(r.get("time_doi_soat")),
            "time_gui_ho_so": iso(r.get("time_gui_ho_so")),
            "time_bhxh_tra_ket_qua": iso(r.get("time_bhxh_tra_ket_qua")),
            # Ở card này `ngay_cho` là SỐ NGÀY BHXH ĐÃ DÙNG để trả lời (gửi → nhận
            # kết quả), không phải số ngày còn đang chờ — hồ sơ ở đây đều đã xong.
            "ngay_cho": r.get("ngay_cho"),
        }

    @staticmethod
    def _bao(ma, res, phieu_thu=None, ho_so=None, total=None, limit=None,
             offset=None, moc=None, moc_label=None, gia_tri=None,
             tong_hop=None, tuy_chon=None, loc=None) -> dict:
        return {
            "card": ma, "card_label": NHAN[ma],
            "moc": moc, "moc_label": moc_label,
            "gia_tri_card": gia_tri, "don_vi_card": DON_VI[ma],
            "phieu_thu": phieu_thu or [],
            "ho_so": ho_so or [],
            "total": res.get("total") if total is None else total,
            "limit": res.get("limit") if limit is None else limit,
            "offset": res.get("offset") if offset is None else offset,
            "tong_hop": tong_hop or {},
            # Danh mục lọc — MỖI CARD MỘT BỘ KHÁC NHAU (xem `schemas.py`). Giữ
            # nguyên dict rỗng khi card không có bộ lọc nào để giao diện đọc
            # `tuy_chon.khoa` vô điều kiện mà không nổ.
            "tuy_chon": tuy_chon or {},
            "loc": {k: v for k, v in (loc or {}).items() if v is not None},
        }
