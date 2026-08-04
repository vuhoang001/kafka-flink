"""Business logic /surgeries — 3 danh sách chi tiết của spec.

Spec mô tả BA lần click, và cả ba mở ra cùng một bảng với cùng bộ cột:
  · card "Ca mổ hôm nay" → danh sách ca mổ trong ngày
  · card "Tai biến"      → chỉ ca có ghi nhận tai biến
  · card "Tử vong"       → chỉ ca tử vong sau phẫu thuật

CẢ BA đều nhận bộ lọc Thời gian và bộ lọc Trạng thái. Trước đây chỉ tai biến/tử
vong có lọc thời gian, còn "Ca mổ hôm nay" thì không — nhưng một danh sách ca mổ
không xem lại được hôm qua thì mất hẳn khả năng đối chiếu, và backend vốn đã hỗ
trợ khoảng ngày cho cả ba nên đó chỉ là thiếu sót phía giao diện.

Nên đây là MỘT nghiệp vụ với tham số `loai`, không phải ba. Tách thành ba endpoint
gần giống nhau thì ba bảng sẽ trôi khác nhau dần — thêm cột kíp mổ ở một chỗ, quên
hai chỗ kia — mà đó đúng là thứ spec bắt phải giống hệt.

BỘ LỌC THỜI GIAN: mặc định là ngày báo cáo. Tai biến/tử vong thưa (tỷ lệ ~2% và
~0,3%), xem một ngày thường ra 0–1 dòng nên hai danh sách đó gần như luôn được mở
kèm khoảng ngày rộng hơn.
"""

from functools import partial

from app.shared.song_song import nap_truoc
from app.shared.trino_client import dmy

from .repository import LOC_TAI_BIEN, LOC_TAT_CA, LOC_TU_VONG, SurgeryCasesRepository

# Nhãn trạng thái ca mổ hiện trên bảng.
NHAN_DANG_MO = "Đang mổ"
NHAN_DA_KET_THUC = "Đã kết thúc"

NHAN_LOAI = {
    LOC_TAT_CA: "ca mổ",
    LOC_TAI_BIEN: "ca có tai biến",
    LOC_TU_VONG: "ca tử vong sau phẫu thuật",
}


class SurgeryCasesService:
    def __init__(self, repo: SurgeryCasesRepository):
        self.repo = repo

    def cases(self, loai: str, limit: int,
              tu_ngay: str | None = None, den_ngay: str | None = None,
              trang_thai: str | None = None) -> dict:
        # Hai truy vấn độc lập, cả hai đều chạy → nạp trước song song.
        nap_truoc(partial(self.repo.ca_mo, loai, limit, tu_ngay, den_ngay, trang_thai), self.repo.ngay_bao_cao)

        rows = self.repo.ca_mo(loai, limit, tu_ngay, den_ngay, trang_thai)
        ngay = self.repo.ngay_bao_cao()
        return {
            "items": [self._ca(r) for r in rows] if rows else [],
            "total": len(rows) if rows else 0,
            "loai": loai,
            "ngay": ngay,
            "ngay_label": self._nhan_khoang(loai, ngay, tu_ngay, den_ngay),
        }

    @staticmethod
    def _ca(r: dict) -> dict:
        return {
            "id": r["ca_phau_thuat_id"],
            "ngay_thuc_hien": r.get("ngay_thuc_hien"),
            "time_ket_thuc": r.get("time_ket_thuc"),
            # Chưa có mốc kết thúc = ca CHƯA đóng = đang mổ. Xem bẫy #4 ở
            # common/repository.py — đừng đọc `ma_trang_thai_phong_mo` thay cho nó.
            "trang_thai": NHAN_DA_KET_THUC if r.get("time_ket_thuc") else NHAN_DANG_MO,
            "ma_benh_nhan": r["ma_benh_nhan"],
            "ten_benh_nhan": r["ten_benh_nhan"],
            "ten_dich_vu": r.get("ten_dich_vu") or "—",
            "ten_phong_mo": r.get("ten_phong_mo"),
            "bac_si_chinh": r.get("bac_si_chinh"),
            "bac_si_gay_me": r.get("bac_si_gay_me"),
            "dieu_duong": r.get("dieu_duong"),
            "mo_ta_tai_bien": r.get("mo_ta_tai_bien"),
            "mo_ta_tu_vong": r.get("mo_ta_tu_vong"),
        }

    @staticmethod
    def _nhan_khoang(loai: str, ngay: str | None,
                     tu_ngay: str | None, den_ngay: str | None) -> str | None:
        """Nhãn khoảng thời gian đang xem — FE hiện thẳng dưới tiêu đề bảng.

        Nói rõ đang xem khoảng nào là bắt buộc với hai bảng tai biến/tử vong: cùng
        một bảng rỗng, "hôm nay không có ca nào" và "cả tháng không có ca nào" là
        hai kết luận rất khác nhau.
        """
        nhan = NHAN_LOAI.get(loai, "ca mổ")
        if tu_ngay or den_ngay:
            if tu_ngay and den_ngay:
                khoang = f"{dmy(tu_ngay)} → {dmy(den_ngay)}"
            elif tu_ngay:
                khoang = f"từ {dmy(tu_ngay)}"
            else:
                khoang = f"tới {dmy(den_ngay)}"
            return f"{nhan} · {khoang}"
        return f"{nhan} · ngày {dmy(ngay)}" if ngay else nhan
