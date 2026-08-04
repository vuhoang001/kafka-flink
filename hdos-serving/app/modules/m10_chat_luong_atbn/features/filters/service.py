"""Business logic /filters — dựng mọi dropdown của màn Chất lượng & ATNB.

Đọc không được thì trả MẢNG RỖNG cho đúng bộ lọc đó, không ném lỗi: một dropdown
hỏng không được làm sập cả màn hình, và front-end tự ẩn bộ lọc rỗng.

`la_hien_hanh` đánh dấu kỳ mặc định (rn = 1) — front-end dùng làm giá trị khởi tạo
thay vì tự đoán "phần tử đầu tiên". Danh sách đã sắp mới-trước nên hai cách trùng
nhau hôm nay, nhưng đổi thứ tự sắp một lần là chúng lệch, và lúc đó màn hình mở ra
ở một kỳ cũ mà không ai biết vì sao.
"""

from app.shared.song_song import nap_truoc

from ...common.repository import KY_QUY, KY_THANG
from .repository import FiltersRepository


class FiltersService:
    def __init__(self, repo: FiltersRepository):
        self.repo = repo

    def filters(self) -> dict:
        # 8 truy vấn KHÔNG phụ thuộc nhau và câu nào cũng chạy (không nhánh `if`
        # nào bỏ qua được câu nào), nên nạp trước cả 8 một lượt song song rồi để
        # dict phía dưới trúng cache. Xem `app/shared/song_song.py`.
        nap_truoc(
            lambda: self.repo.ky("fact_danh_gia_tieu_chi_chat_luong", KY_QUY),
            lambda: self.repo.ky("fact_giam_sat_nhiem_khuan", KY_THANG),
            self.repo.thang_co_su_co,
            self.repo.phan_tieu_chi,
            self.repo.phong_ban_ksnk,
            self.repo.chi_tieu_ksnk,
            self.repo.muc_su_co,
            self.repo.trang_thai_rca,
        )
        return {
            "ky_quy": self._ky("fact_danh_gia_tieu_chi_chat_luong", KY_QUY),
            "ky_thang": self._ky("fact_giam_sat_nhiem_khuan", KY_THANG),
            "thang_su_co": [r["thang"] for r in (self.repo.thang_co_su_co() or [])],
            "phan_tieu_chi": [
                {"ma_phan": r["ma_phan"], "ten_phan": r.get("ten_phan"),
                 "so_tieu_chi": r.get("so_tieu_chi")}
                for r in (self.repo.phan_tieu_chi() or [])],
            "phong_ban_ksnk": [
                {"ma_phong_ban": r["ma_phong_ban"], "ten_phong_ban": r.get("ten_phong_ban")}
                for r in (self.repo.phong_ban_ksnk() or [])],
            "chi_tieu_ksnk": [
                {"ma_chi_tieu": r["ma_chi_tieu"], "ten_chi_tieu": r.get("ten_chi_tieu"),
                 "nhom_chi_tieu": r.get("nhom_chi_tieu")}
                for r in (self.repo.chi_tieu_ksnk() or [])],
            "muc_su_co": [
                {"ma_loai_su_co": r["ma_loai_su_co"], "mo_ta": r.get("loai_su_co_decs")}
                for r in (self.repo.muc_su_co() or [])],
            "trang_thai_rca": [
                {"ma_trang_thai": r["ma_trang_thai"],
                 "mo_ta": r.get("mo_ta_trang_thai_rca"),
                 "la_da_dong": bool(r.get("la_da_dong"))}
                for r in (self.repo.trang_thai_rca() or [])],
        }

    def _ky(self, fact: str, loai_ky: str) -> list[dict]:
        rows = self.repo.ky(fact, loai_ky)
        return [{"ma_ky": r["ma_ky"], "ten_ky": r.get("ten_ky"),
                 "loai_ky": r.get("loai_ky"), "la_hien_hanh": r.get("rn") == 1}
                for r in (rows or [])]
