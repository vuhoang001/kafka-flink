"""Business logic /billing-alerts — bảng Cảnh báo sai lệch chỉ định/thanh toán.

Bốn cột spec đánh Display = Yes: Nguồn (khoa) · Mô tả (lỗi RPA) · Số tiền (rủi ro
xuất toán) · và ngữ cảnh hồ sơ. Cột "Phát hiện" và "Action" spec đánh Display =
No — Action là chức năng phát triển sau, còn "Phát hiện" trùng thông tin với mốc
đối soát đã có trong `time_doi_soat`.

BẢNG NÀY LÀ ĐÍCH ĐẾN CỦA CARD "SAI LỆCH RPA PHÁT HIỆN": bấm vào card là mở bảng
với ĐÚNG bộ lọc của card (ngày đối soát mới nhất có lỗi). Vì thế tổng tiền của
bảng phải bằng số trên card — hai bên dùng chung điều kiện `kq_ra_soat <> 'OK'`
và cùng một ngày neo, không phải hai câu tự viết.

`de_xuat` được trả cùng `loi_rpa`: một cảnh báo không kèm hành động thì kế toán
phải tự tra quy trình, và mỗi người tra ra một cách xử lý khác nhau.
"""

from app.shared import gold
from app.shared.song_song import nap_truoc
from app.shared.tien import nhan_tien
from .repository import BillingAlertsRepository

TRANG_MAC_DINH, TRANG_TRAN = 20, 100
CHUA_DOC_DUOC = "chưa đọc được kho dữ liệu"


class BillingAlertsService:
    def __init__(self, repo: BillingAlertsRepository):
        self.repo = repo

    def alerts(self, ngay=None, ma_phong_ban=None, limit=None, offset=None, q=None) -> dict:
        n = gold.safe_limit(limit, default=TRANG_MAC_DINH, maximum=TRANG_TRAN)
        off = max(0, int(offset or 0))
        khoa = gold.safe_str(ma_phong_ban) if ma_phong_ban else None
        # `safe_str` nhân đôi nháy đơn — bắt buộc, vì `q` là chữ người dùng gõ và
        # nó được ghép thẳng vào literal SQL. Cắt khoảng trắng trước khi kiểm rỗng:
        # gõ vài dấu cách rồi xoá là một chuỗi "có nội dung" theo `if q`, và bộ lọc
        # LIKE '%   %' im lặng cắt sạch bảng.
        tim = gold.safe_str(q.strip()) if q and q.strip() else None
        # Ngày do người dùng chọn phải đúng dạng ISO trước khi ghép vào `DATE '…'`:
        # chuỗi lạ là LỖI CÚ PHÁP SQL, cả câu hỏng chứ không phải lọc trượt.
        chon = gold.safe_date(ngay, "ngay") if ngay else None
        neo = self.repo.ngay_doi_soat_moi()
        dang_xem = chon or neo

        # Bốn truy vấn độc lập (cùng chỉ cần `dang_xem` đã có ở trên) → song song.
        # Hai câu danh mục (khoa · ngày có lỗi) đi cùng lượt này chứ không gọi lúc
        # dựng response: nối đuôi thì mỗi lần lật trang phải chờ thêm hai vòng
        # Trino chỉ để dựng lại hai cái dropdown vốn không đổi.
        nap_truoc(
            lambda: self.repo.danh_sach(dang_xem, khoa, n, off, tim),
            lambda: self.repo.tong_hop(dang_xem, khoa, tim),
            lambda: self.repo.khoa_co_canh_bao(dang_xem),
            self.repo.ngay_co_loi,
        )

        rows = self.repo.danh_sach(dang_xem, khoa, n, off, tim)
        tong = self.repo.tong_hop(dang_xem, khoa, tim)
        if rows is None:
            return {"items": [], "total": 0, "limit": n, "offset": off,
                    "ngay": dang_xem, "nhan": CHUA_DOC_DUOC, "ma_phong_ban": khoa,
                    "q": q, "khoa": [], "ngay_options": [],
                    "tong_rui_ro": 0, "tong_rui_ro_nhan": nhan_tien(0), "so_khoa": 0}

        rui_ro = float((tong or {}).get("tong_rui_ro") or 0)
        return {
            "items": [self._row(r) for r in rows],
            "total": (tong or {}).get("tong") or 0,
            "limit": n, "offset": off,
            "ngay": dang_xem,
            "nhan": (f"đối soát {dang_xem[8:10]}/{dang_xem[5:7]}" if dang_xem
                     else "chưa hồ sơ nào được đối soát"),
            "ma_phong_ban": khoa,
            "q": q,
            # Options của ô lọc khoa — đi kèm trang dữ liệu thay vì bắt front-end
            # gọi thêm một endpoint danh mục. Với phân trang phía server, front-end
            # KHÔNG còn cầm cả bảng để tự rút ra danh sách khoa nữa.
            "khoa": [{"ma_phong_ban": r["ma_phong_ban"],
                      "ten_phong_ban": r["ten_phong_ban"],
                      "so_ho_so": r["so_ho_so"]}
                     for r in (self.repo.khoa_co_canh_bao(dang_xem) or [])],
            # Options của ô lọc THỜI GIAN — chỉ những ngày RPA thật sự tìm ra lỗi.
            # Danh sách rời rạc thay vì ô lịch: xem `ngay_co_loi()`.
            #
            # KHÔNG phụ thuộc `dang_xem`: chọn một ngày xong mà danh sách chỉ còn
            # ngày đó thì hết đường quay lại — cùng nguyên tắc với danh mục khoa.
            "ngay_options": [{"ngay": r["ngay"], "so_ho_so": r["so_ho_so"]}
                             for r in (self.repo.ngay_co_loi() or [])],
            "tong_rui_ro": rui_ro,
            "tong_rui_ro_nhan": nhan_tien(rui_ro),
            "so_khoa": (tong or {}).get("so_khoa") or 0,
        }

    def _row(self, r: dict) -> dict:
        return {
            "ma_ho_so": r["ma_ho_so"],
            "ma_benh_nhan": r.get("ma_benh_nhan"),
            "ten_benh_nhan": r.get("ten_benh_nhan"),
            # "Nguồn" của spec = phòng ban phát sinh sai lệch.
            "ma_phong_ban": r.get("ma_phong_ban"),
            "ten_phong_ban": r.get("ten_phong_ban"),
            "ma_benh_chinh": r.get("ma_benh_chinh"),
            "ten_benh_chinh": r.get("ten_benh_chinh"),
            "tong_chi": self._f(r.get("tong_chi")),
            "bhxh_de_nghi_tt": self._f(r.get("bhxh_de_nghi_tt")),
            "bn_tu_tra": self._f(r.get("bn_tu_tra")),
            "kq_ra_soat": r.get("kq_ra_soat"),
            "so_tien_rui_ro": self._f(r.get("so_tien_rui_ro")),
            "loi_rpa": r.get("loi_rpa"),
            "de_xuat": r.get("de_xuat"),
            "lan_nop_dau": None if r.get("lan_nop_dau") is None else bool(r["lan_nop_dau"]),
            "trang_thai": r.get("trang_thai_hien_tai"),
            "trang_thai_label": r.get("mo_ta_trang_thai"),
            "time_doi_soat": self._iso(r.get("time_doi_soat")),
            "time_gui_ho_so": self._iso(r.get("time_gui_ho_so")),
            "time_bhxh_tra_ket_qua": self._iso(r.get("time_bhxh_tra_ket_qua")),
            # `ngay_cho` chỉ có nghĩa khi hồ sơ ĐÃ GỬI — chưa gửi thì chưa có gì để
            # chờ, và một số ngày ở đó sẽ bị đọc thành "đang tồn đọng".
            "ngay_cho": r.get("ngay_cho") if r.get("time_gui_ho_so") else None,
            # Tỷ lệ rủi ro trên tổng chi của CHÍNH hồ sơ đó — đây là con số spec
            # gọi là "lệch 1,2%". Chia cho doanh thu toàn viện là ra một số khác
            # hẳn và không dùng để xử lý hồ sơ được.
            "ty_le_lech": self._ty_le(r.get("so_tien_rui_ro"), r.get("tong_chi")),
        }

    @staticmethod
    def _f(v) -> float | None:
        return None if v is None else float(v)

    @staticmethod
    def _iso(v) -> str | None:
        return None if v is None else str(v).replace(" ", "T")[:19]

    @staticmethod
    def _ty_le(tu, mau) -> float | None:
        if not mau:
            return None
        return round(float(tu or 0) / float(mau) * 100, 2)
