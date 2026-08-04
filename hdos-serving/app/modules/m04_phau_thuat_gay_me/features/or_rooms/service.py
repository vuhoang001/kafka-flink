"""Business logic /operating-rooms — danh sách phòng mổ + trạng thái.

Spec đòi 5 cột: Mã phòng mổ · Dịch vụ đang thực hiện · Bác sĩ chính · Trạng thái ·
Thời gian còn lại. Đủ cả 5 từ `fact_phau_thuat` + `dim_phong_mo`.

KHÔNG có "timeline ca mổ đang diễn ra" (vào phòng → gây mê → rạch da → đóng da):
spec đánh dấu No vì HIS EHC không lưu các mốc đó. Endpoint /active-surgery của bản
mock đã BỎ HẲN chứ không trả timeline bịa — 6 bước với giờ giả trông y hệt thật.
"""

from app.shared.song_song import nap_truoc
from app.shared.trino_client import dmy

from ...common.repository import TT_MAC_DINH
from .repository import OrRoomsRepository


class OrRoomsService:
    def __init__(self, repo: OrRoomsRepository):
        self.repo = repo

    def rooms(self) -> dict:
        # Hai truy vấn độc lập, cả hai đều chạy → nạp trước song song.
        nap_truoc(self.repo.phong_mo, self.repo.ngay_bao_cao)

        rows = self.repo.phong_mo()
        ngay = self.repo.ngay_bao_cao()
        if rows is None:
            return {"rooms": [], "ngay": ngay, "ngay_label": None}
        return {
            "rooms": [self._phong(r) for r in rows],
            "ngay": ngay,
            "ngay_label": f"ngày {dmy(ngay)}" if ngay else None,
        }

    def _phong(self, r: dict) -> dict:
        dang_mo = r.get("ca_phau_thuat_id") is not None
        con_lai = r.get("con_lai_phut")
        return {
            "ma_phong_mo": r["ma_phong_mo"],
            "ten_phong_mo": r.get("ten_phong_mo") or r["ma_phong_mo"],
            # Phòng không có ca nào trong ngày → không có dòng fact để đọc trạng
            # thái. "Sẵn sàng" là mặc định đúng: phòng trống, không ai đang dùng.
            "trang_thai": r.get("trang_thai") or TT_MAC_DINH,
            "dang_mo": dang_mo,
            "ten_dich_vu": r.get("ten_dich_vu"),
            "benh_nhan": r.get("benh_nhan_ten"),
            "bac_si_chinh": r.get("bac_si_chinh"),
            "bat_dau": r.get("bat_dau"),
            "con_lai_phut": con_lai,
            "con_lai_label": self._nhan_con_lai(dang_mo, con_lai),
        }

    @staticmethod
    def _nhan_con_lai(dang_mo: bool, con_lai: int | None) -> str | None:
        """Nhãn tiếng Việt cho FE hiện thẳng, khỏi mỗi nơi tự định dạng một kiểu.

        Ca quá giờ chuẩn nói rõ là "quá N phút" chứ không hiện số âm: số âm trên
        màn hình vận hành đọc như lỗi hệ thống, trong khi đây là tình huống thật và
        là tình huống đáng chú ý nhất.
        """
        if not dang_mo or con_lai is None:
            return None
        if con_lai < 0:
            return f"quá {abs(con_lai)} phút so với giờ chuẩn"
        return f"còn ~{con_lai} phút"
