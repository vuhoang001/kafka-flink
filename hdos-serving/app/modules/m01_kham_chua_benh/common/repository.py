"""Base repository dùng chung cho mọi nghiệp vụ m01.

Giữ `db` (nguồn thực thi) + 4 nguồn dữ liệu + các FRAGMENT SQL lặp lại (ngày đăng
ký, phút chờ, ngày mới nhất, filter ngày, đếm tổng). Repository của từng nghiệp vụ
kế thừa class này rồi chỉ thêm câu query riêng của nó.
"""

from functools import partial
from typing import Any

from app.core.database import Database
from app.core.sources import KcbSources
from app.shared.song_song import nap_truoc


class BaseKcbRepository:
    def __init__(self, db: Database, sources: KcbSources):
        self.db = db
        self.silver = sources.silver
        self.silver_dm = sources.silver_dm
        self.polaris_silver = sources.polaris_silver
        self.dm = sources.dm

    def _q(self, sql: str, fallback: Any):
        return self.db.query_or(sql, fallback)

    def _sql_count(self, frm: str, where: str) -> str:
        return f"SELECT count(*) AS total {frm}{where}"

    def _count(self, frm: str, where: str) -> int:
        rows = self._q(self._sql_count(frm, where), None)
        return int(rows[0]["total"]) if rows and rows[0]["total"] else 0

    def _dem_va_lay(self, frm: str, where: str, sql_trang: str) -> tuple[list[dict], int]:
        """Đếm tổng + lấy một trang, chạy SONG SONG thay vì nối tiếp.

        Mọi drawer phân trang đều cần hai câu: `count(*)` cho số tổng và câu lấy
        trang. Chúng ĐỘC LẬP với nhau, nhưng viết tuần tự thì độ trễ cộng dồn —
        đo trên .60 ngày 03/08/2026, `/m01/patients-in-exam` mất ~2,0s nguội trong
        khi không câu nào của nó chạm 1s.
        `nap_truoc` chạy cả hai một lượt để làm nóng cache, rồi hai lệnh tuần tự
        phía dưới chỉ còn là lấy từ cache ra.

        ⚠️ PHẢI DÙNG ĐÚNG CHUỖI SQL cho cả lượt nạp trước lẫn lượt thật — khoá cache
        là NGUYÊN VĂN câu SQL (luật 2 ở `app/shared/song_song.py`). Vì thế hàm này
        NHẬN chuỗi `sql_trang` chứ không tự dựng lại: dựng lại là mở đường cho hai
        chuỗi lệch nhau một dấu cách, và khi đó nạp trước chỉ tổ chạy thêm một câu
        không ai dùng.

        Cache tắt (`HDOS_QUERY_CACHE_TTL=0`) thì `nap_truoc` tự bỏ qua và đường đi
        y hệt bản tuần tự cũ — không chạy hai lần.
        """
        sql_dem = self._sql_count(frm, where)
        nap_truoc(partial(self._q, sql_dem, None), partial(self._q, sql_trang, []))

        rows = self._q(sql_dem, None)
        total = int(rows[0]["total"]) if rows and rows[0]["total"] else 0
        return self._q(sql_trang, []), total

    # ── Fragment cho SILVER_DM (các drawer phân trang) ───────────────────────
    def _ngay_dk_dm(self, col: str = "time_dang_ky_kham") -> str:
        """Ngày đăng ký khám (DATE) trên SILVER_DM."""
        return f"date({self.silver_dm.ts(col)})"

    def _cho_phut_dm(self, alias: str = "") -> str:
        """Phút chờ trên SILVER_DM; lượt chưa vào khám → chờ tới current_timestamp."""
        p = f"{alias}." if alias else ""
        return (
            f"date_diff('minute', {self.silver_dm.ts(f'{p}time_dang_ky_kham')}, "
            f"COALESCE({self.silver_dm.ts(f'{p}time_bat_dau_kham')}, current_timestamp))"
        )

    # ── Fragment cho SILVER (đọc thẳng iceberg ingest) ───────────────────────
    @property
    def _cho_phut_silver(self) -> str:
        return "date_diff('minute', time_dang_ky_kham, time_bat_dau_kham)"

    @property
    def _ngay_bao_cao_silver(self) -> str:
        """Ngày báo cáo của các widget đọc thẳng SILVER = HÔM NAY (29/07/2026).

        Trước đây là `max(date(time_dang_ky_kham))` — ngày mới nhất CÓ dữ liệu.
        Bỏ vì nhãn trên màn hình nói "hôm nay" trong khi số là của ngày cũ: hôm
        nào ingest chưa chạy thì dashboard vẫn hiện số hôm qua như thể vừa cập
        nhật, không ai biết. Nay chưa nạp thì widget ra 0/rỗng — đó là tín hiệu
        báo ingest chưa chạy, không phải lỗi hiển thị.

        `current_date` theo timezone SESSION, mà session luôn Asia/Ho_Chi_Minh
        (TRINO_TIMEZONE trong app/shared/trino_client.py) — khớp với giờ VN lưu
        trong `time_dang_ky_kham`. Chạy session UTC thì từ 00:00–07:00 giờ VN sẽ
        lọc nhầm sang ngày hôm trước.
        """
        return "current_date"

    # ── Fragment cho DM (mart đã tổng hợp) ───────────────────────────────────
    def _ngay_moi_nhat(self, table: str) -> str:
        return f"(SELECT max(ngay) FROM {self.dm.table(table)})"

    def _ngay_filter_dm(self, table: str, ngay: str | None) -> str:
        if ngay:
            return f"WHERE ngay = DATE '{ngay}'"
        return f"WHERE ngay = {self._ngay_moi_nhat(table)}"
