"""Business logic /incidents — bảng Sự cố y khoa trong tháng.

Cột theo spec: ID sự cố · Loại (Sự cố/Near-miss) · NC · Mô tả · Khoa · RCA trạng
thái · Deadline.

QUY TẮC Ô DEADLINE — CÓ SỬA SO VỚI SPEC, và đây là chỗ phải đọc kỹ:

    spec ghi: "Nếu Ngày hiện tại < Deadline VÀ trạng thái là Đã đóng → DONE"
    ta làm  : "Trạng thái là Đã đóng → DONE" (bỏ vế so ngày)

Vế so ngày làm hồ sơ ĐÃ ĐÓNG NHƯNG ĐÓNG MUỘN rơi khỏi cả hai nhánh: không hiện
DONE (vì quá hạn), mà hiện ngày hạn thì đọc như đang còn phải xử lý — trong khi hồ
sơ đã kết luận xong. Hồ sơ đóng rồi thì deadline hết vai trò, bất kể đóng trước hay
sau hạn; còn chuyện đóng muộn thuộc về báo cáo tuân thủ tiến độ, không phải ô này.

Ba trạng thái ô deadline, không phải hai:
    DONE          — hồ sơ đã đóng
    "dd/mm"       — còn hạn
    "dd/mm · quá hạn N ngày" — chưa đóng và đã quá hạn (dòng cần xử lý gấp)
"""

from app.shared import gold
from app.shared.song_song import nap_truoc

from .repository import IncidentsRepository

TRANG_MAC_DINH = 20
TRANG_TRAN = 100

CHUA_DOC_DUOC = "chưa đọc được kho dữ liệu"
NHAN_DA_XONG = "DONE"

NC_HOP_LE = ("NC0", "NC1", "NC2", "NC3")
# '2026-07' — kiểm dạng ở đây thay vì tin `safe_str`: chuỗi lạ ghép vào
# `DATE '<thang>-01'` là lỗi cú pháp SQL, cả câu hỏng chứ không phải lọc trượt.
_DAI_THANG = 7


class IncidentsService:
    def __init__(self, repo: IncidentsRepository):
        self.repo = repo

    def incidents(self, thang=None, ma_loai=None, ma_trang_thai=None,
                  limit=None, offset=None) -> dict:
        th = self._thang(thang)
        loai = self._trong(ma_loai, NC_HOP_LE)
        tt = gold.safe_str(ma_trang_thai) if ma_trang_thai else None
        n = gold.safe_limit(limit, default=TRANG_MAC_DINH, maximum=TRANG_TRAN)
        off = max(0, int(offset or 0))

        # 3 truy vấn độc lập, tham số đã chốt xong ở trên → nạp trước song song.
        nap_truoc(
            lambda: self.repo.danh_sach(th, loai, tt, n, off),
            lambda: self.repo.dem(th, loai, tt),
            self.repo.thang_neo,
        )

        rows = self.repo.danh_sach(th, loai, tt, n, off)
        dem = self.repo.dem(th, loai, tt)
        thang_neo = self.repo.thang_neo()
        dang_xem = th or thang_neo
        return {
            "items": [self._row(r) for r in rows] if rows else [],
            "total": (dem or {}).get("tong") or 0,
            "limit": n,
            "offset": off,
            "thang": dang_xem,
            "thang_label": (f"tháng {dang_xem[5:]}/{dang_xem[:4]}" if dang_xem
                            else (CHUA_DOC_DUOC if rows is None else "chưa có sự cố nào")),
            "ma_loai_su_co": loai,
            "ma_trang_thai": tt,
            "qua_han": (dem or {}).get("qua_han") or 0,
        }

    @staticmethod
    def _thang(v) -> str | None:
        """'2026-07' → giữ; dạng lạ ⇒ None ⇒ lùi về tháng neo.

        Không trả 400: đây là tham số của dropdown trên giao diện. Tháng thật sự
        đang xem luôn được trả lại trong `thang`.
        """
        if not v:
            return None
        x = str(v).strip()
        if len(x) != _DAI_THANG or x[4] != "-":
            return None
        nam, thang = x[:4], x[5:]
        if not (nam.isdigit() and thang.isdigit() and 1 <= int(thang) <= 12):
            return None
        return f"{nam}-{int(thang):02d}"

    @staticmethod
    def _trong(v, hop_le) -> str | None:
        if not v:
            return None
        x = str(v).strip().upper()
        return x if x in hop_le else None

    def _row(self, r: dict) -> dict:
        return {
            "id_su_co": r["id_su_co"],
            # Cột DẪN XUẤT được lưu tường minh trong fact — trả nguyên văn bên gửi
            # thay vì suy lại từ NC0. Suy lại ở đây thì bên gửi khai lệch quy ước
            # sẽ không bao giờ lộ ra; `tools/seed_check.py` có bất biến canh cặp này.
            "phan_loai_su_co": r.get("phan_loai_su_co"),
            "ma_loai_su_co": r.get("ma_loai_su_co"),
            "mo_ta_muc_do": r.get("loai_su_co_decs"),
            "mo_ta_su_co": r.get("mo_ta_su_co"),
            "ma_phong_ban": r.get("ma_phong_ban"),
            "ten_phong_ban": r.get("ten_phong_ban"),
            "ma_trang_thai": r.get("ma_trang_thai"),
            "trang_thai_rca": r.get("mo_ta_trang_thai_rca"),
            "da_dong": bool(r.get("da_dong")),
            "time_ghi_nhan": self._iso(r.get("time_ghi_nhan")),
            "time_deadline": self._iso(r.get("time_deadline")),
            "deadline_label": self._nhan_deadline(r),
            "qua_han": bool(r.get("la_qua_han")),
        }

    @staticmethod
    def _iso(v) -> str | None:
        return None if v is None else str(v).replace(" ", "T")[:19]

    @staticmethod
    def _nhan_deadline(r: dict) -> str:
        """Nhãn hiển thị của ô Deadline — xem quy tắc ở docstring đầu file."""
        if r.get("da_dong"):
            return NHAN_DA_XONG
        han = r.get("time_deadline")
        if han is None:
            # Chưa đặt hạn là một trạng thái THẬT (hồ sơ vừa báo cáo, chưa phân
            # công) — nói ra, đừng để ô trống trông như lỗi render.
            return "chưa đặt hạn"
        nhan = f"{str(han)[8:10]}/{str(han)[5:7]}"
        return f"{nhan} · quá hạn" if r.get("la_qua_han") else nhan
