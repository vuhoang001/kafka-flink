"""Business logic /insurance-claims — bảng "Hồ sơ BHYT đang xử lý" (tab Revenue Cycle).

Cột theo spec: Mã hồ sơ · Bệnh nhân · Tên bệnh (mã ICD + tên) · Tổng tiền đề nghị ·
Kết quả · Lý do. Cột "Action" spec đánh Display = No (phát triển sau).

QUY TẮC MÀU CỦA SPEC được giữ nguyên, chỉ đổi chỗ tính: spec mô tả ba trạng thái
OK→Nộp (xanh) · Lỗi→Sửa (vàng) · Từ chối→Re-submit (đỏ). Ba nhánh đó KHÔNG map
1-1 vào `trang_thai_hien_tai` mà là TỔ HỢP của hai cột:

    trang_thai = TU_CHOI                    → "Re-submit"  (đỏ)   — BHXH đã từ chối
    kq_ra_soat <> 'OK'                      → "Sửa"        (vàng) — RPA nội bộ bắt lỗi
    còn lại (chưa gửi / đang chờ, hồ sơ sạch) → "Nộp"/"Chờ" (xanh)

Tính ở service chứ không ở SQL vì nó là quy tắc HIỂN THỊ: đổi cách gọi tên hành
động không nên phải sửa câu truy vấn, và ngược lại.

"LÝ DO" LẤY TỪ `loi_RPA`, KHÔNG PHẢI TỪ MỘT CỘT `ly_do` RIÊNG. Câu SQL của spec
nhắc `f.ly_do` nhưng bảng Fact của chính spec không có cột nào tên như vậy — thứ
gần nhất và đúng nghĩa nhất là mô tả lỗi RPA phát hiện, kèm `de_xuat` là hành động
đề nghị. Với hồ sơ bị BHXH từ chối mà RPA không bắt được lỗi nào thì lý do để
trống — đó là trạng thái THẬT (bảo hiểm từ chối vì lý do ngoài phạm vi RPA quét),
không phải thiếu dữ liệu.
"""

from app.shared import gold
from app.shared.song_song import nap_truoc
from app.shared.tien import nhan_tien
from .repository import InsuranceClaimsRepository

TRANG_MAC_DINH, TRANG_TRAN = 20, 100
CHUA_DOC_DUOC = "chưa đọc được kho dữ liệu"

# Nhãn hành động + màu, theo quy tắc ở docstring đầu file.
HD_RESUBMIT = ("Re-submit", "critical")
HD_SUA = ("Sửa", "warning")
HD_NOP = ("Nộp", "success")
HD_CHO = ("Chờ BHXH", "info")

TT_TU_CHOI, TT_CHUA_GUI = "TU_CHOI", "CHUA_GUI"


class InsuranceClaimsService:
    def __init__(self, repo: InsuranceClaimsRepository):
        self.repo = repo

    def claims(self, thang=None, trang_thai=None, ma_phong_ban=None,
               limit=None, offset=None) -> dict:
        n = gold.safe_limit(limit, default=TRANG_MAC_DINH, maximum=TRANG_TRAN)
        off = max(0, int(offset or 0))
        th = self._thang(thang)
        tt = gold.safe_str(trang_thai) if trang_thai else None
        khoa = gold.safe_str(ma_phong_ban) if ma_phong_ban else None

        neo = self.repo.thang_neo()
        dang_xem = th or neo
        # 3 truy vấn còn lại độc lập nhau (đều chỉ cần `dang_xem` đã có ở trên) →
        # nạp trước song song. `thang_neo` PHẢI chạy trước vì ba câu này lấy tháng
        # từ nó, nên nó không vào được lượt song song này.
        nap_truoc(
            lambda: self.repo.danh_sach(dang_xem, tt, khoa, n, off),
            lambda: self.repo.tong_hop(dang_xem, tt, khoa),
            lambda: self.repo.theo_trang_thai(dang_xem),
        )

        rows = self.repo.danh_sach(dang_xem, tt, khoa, n, off)
        tong = self.repo.tong_hop(dang_xem, tt, khoa)
        chip = self.repo.theo_trang_thai(dang_xem)
        if rows is None:
            return {"items": [], "total": 0, "limit": n, "offset": off,
                    "thang": dang_xem, "nhan": CHUA_DOC_DUOC, "trang_thai": tt,
                    "ma_phong_ban": khoa, "tong_de_nghi": 0,
                    "tong_de_nghi_nhan": nhan_tien(0), "tong_rui_ro": 0,
                    "theo_trang_thai": []}

        de_nghi = float((tong or {}).get("tong_de_nghi") or 0)
        return {
            "items": [self._row(r) for r in rows],
            "total": (tong or {}).get("tong") or 0,
            "limit": n, "offset": off,
            "thang": dang_xem,
            "nhan": (f"tháng {dang_xem[5:]}/{dang_xem[:4]}" if dang_xem
                     else "chưa hồ sơ nào được đối soát"),
            "trang_thai": tt, "ma_phong_ban": khoa,
            "tong_de_nghi": de_nghi,
            "tong_de_nghi_nhan": nhan_tien(de_nghi),
            "tong_rui_ro": float((tong or {}).get("tong_rui_ro") or 0),
            "theo_trang_thai": [{"ma_trang_thai": c["ma_trang_thai"],
                                 "mo_ta": c["mo_ta_trang_thai"],
                                 "so_luong": c["so_luong"]} for c in (chip or [])],
        }

    # ── Tiện ích ─────────────────────────────────────────────────────────────
    def _row(self, r: dict) -> dict:
        hanh_dong, mau = self._hanh_dong(r)
        return {
            "ma_ho_so": r["ma_ho_so"],
            "ma_benh_nhan": r.get("ma_benh_nhan"),
            "ten_benh_nhan": r.get("ten_benh_nhan"),
            "ma_phong_ban": r.get("ma_phong_ban"),
            "ten_phong_ban": r.get("ten_phong_ban"),
            "ma_benh_chinh": r.get("ma_benh_chinh"),
            "ten_benh_chinh": r.get("ten_benh_chinh"),
            # Cột "Tên bệnh" của spec: "K51.0 - Viêm loét toàn bộ đại tràng mãn
            # tính". Ghép ở đây để hai bảng cùng hiện một dạng chuỗi.
            "nhan_benh": self._nhan_benh(r),
            "tong_chi": self._f(r.get("tong_chi")),
            "bhxh_de_nghi_tt": self._f(r.get("bhxh_de_nghi_tt")),
            "bn_tu_tra": self._f(r.get("bn_tu_tra")),
            "kq_ra_soat": r.get("kq_ra_soat"),
            "so_tien_rui_ro": self._f(r.get("so_tien_rui_ro")),
            "loi_rpa": r.get("loi_rpa"),
            "de_xuat": r.get("de_xuat"),
            "ly_do": r.get("loi_rpa") or None,      # cột "Lý do" của spec
            "lan_nop_dau": None if r.get("lan_nop_dau") is None else bool(r["lan_nop_dau"]),
            "trang_thai": r.get("trang_thai_hien_tai"),
            "trang_thai_label": r.get("mo_ta_trang_thai"),
            "hanh_dong": hanh_dong, "muc_do": mau,
            "time_doi_soat": self._iso(r.get("time_doi_soat")),
            "time_gui_ho_so": self._iso(r.get("time_gui_ho_so")),
            "time_bhxh_tra_ket_qua": self._iso(r.get("time_bhxh_tra_ket_qua")),
            "ngay_cho": r.get("ngay_cho") if r.get("time_gui_ho_so") else None,
        }

    @staticmethod
    def _hanh_dong(r: dict) -> tuple[str, str]:
        """Quy tắc ba nhánh của spec — xem docstring đầu file."""
        if r.get("trang_thai_hien_tai") == TT_TU_CHOI:
            return HD_RESUBMIT
        if (r.get("kq_ra_soat") or "OK") != "OK":
            return HD_SUA
        return HD_NOP if r.get("trang_thai_hien_tai") == TT_CHUA_GUI else HD_CHO

    @staticmethod
    def _nhan_benh(r: dict) -> str | None:
        ma, ten = r.get("ma_benh_chinh"), r.get("ten_benh_chinh")
        if not ma:
            return None
        return f"{ma} - {ten}" if ten else ma

    @staticmethod
    def _f(v) -> float | None:
        return None if v is None else float(v)

    @staticmethod
    def _iso(v) -> str | None:
        return None if v is None else str(v).replace(" ", "T")[:19]

    @staticmethod
    def _thang(v) -> str | None:
        """'2026-07' → giữ; dạng lạ ⇒ None ⇒ lùi về tháng neo.

        Không trả 400: đây là tham số của dropdown trên giao diện, và tháng thật sự
        đang xem luôn được trả lại trong `thang`. (Cùng cách xử lý với
        `m10/features/incidents`.)
        """
        if not v:
            return None
        x = str(v).strip()
        if len(x) != 7 or x[4] != "-":
            return None
        nam, thang = x[:4], x[5:]
        if not (nam.isdigit() and thang.isdigit() and 1 <= int(thang) <= 12):
            return None
        return f"{nam}-{int(thang):02d}"
