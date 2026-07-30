"""Base repository dùng chung cho mọi nghiệp vụ m10 (chất lượng & ATNB).

Giữ `db` (nguồn thực thi), nguồn dữ liệu, và các FRAGMENT SQL lặp lại. Repository
của từng nghiệp vụ kế thừa class này rồi chỉ thêm câu query riêng.

MỘT NGUỒN DUY NHẤT: `silver` — luồng ingest của ta. M10 không có mart partner nào
để đọc (xem `ChatLuongSources`).

BẢY CÁI BẪY CỦA DỮ LIỆU CHẤT LƯỢNG — đừng lặp lại:

1. NEO THEO KỲ, KHÔNG THEO `current_date`. Ba nghiệp vụ neo theo ba thứ khác nhau:
       83 tiêu chí  → QUÝ mới nhất CÓ DỮ LIỆU trong fact
       KSNK         → THÁNG mới nhất CÓ DỮ LIỆU trong fact
       Sự cố y khoa → THÁNG của mốc ghi nhận MỚI NHẤT
   Và `ma_ky` là CHUỖI KHÔNG ĐƯỢC TỊNH TIẾN khi seed reset (xem NO_SHIFT_COLS
   trong `tools/seed_reset.py`), nên sau vài lần reset, kỳ đánh giá và mốc ghi
   nhận sự cố có thể lệch nhau vài tháng. Đó là lý do mỗi card mang NHÃN KỲ RIÊNG
   thay vì một nhãn chung cho cả màn hình.

2. SẮP XẾP KỲ BẰNG (nam, so_ky), KHÔNG BẰNG `ma_ky`. Sắp chuỗi thì "2026-M10"
   đứng trước "2026-M2", và "kỳ trước" trỏ nhầm kỳ — sai lệch mà card vẫn hiện
   một con số trông hợp lý.

3. LỌC HAI CỜ CỦA BẢNG 83 TIÊU CHÍ, và lọc bằng `coalesce`:
       ban_ghi_hieu_luc = false → bản ghi đã bị thay thế, KHÔNG được đếm
       co_du_lieu       = false → tiêu chí không áp dụng / chưa chấm, KHÔNG vào MẪU SỐ
   Bỏ điều kiện thứ hai là lỗi mà chính spec cảnh báo: bệnh viện không áp dụng 4
   tiêu chí phần E mà vẫn chia cho 83 thì điểm trung bình bị kéo xuống. Dùng
   `coalesce(cờ, true)` chứ không `WHERE cờ`: bên gửi không điền cờ (NULL) thì
   `WHERE cờ` loại sạch mọi dòng và màn hình trắng, trong khi ý nghĩa mặc định của
   một bản ghi mới nộp là "đang hiệu lực, có số liệu".

4. TỶ LỆ NHIỄM KHUẨN LÀ SỐ PHI CỘNG — luôn gộp TỬ và MẪU rồi mới chia, KHÔNG bao
   giờ `avg(ty_le)`. Trung bình cộng tỷ lệ của các khoa KHÔNG bằng tỷ lệ toàn
   viện (khoa 1 ca/100 ngày và khoa 9 ca/900 ngày: avg = 1.0 nhưng thật là 1.0…
   đổi mẫu số thành 100/900 là ra 5.0 vs 1.0). Cột `ty_le` bên gửi tính CHỈ dùng
   để đối chiếu, không dùng để tổng hợp.

5. KHÔNG GỘP CHỈ TIÊU KHÁC HỆ SỐ VÀO CÙNG MỘT PHÉP CHIA. `he_so_quy_doi` = 1000
   (ca/1000 ngày-thiết bị) hoặc 100 (% lượt). Cộng mẫu số của SSI (số ca phẫu
   thuật) vào mẫu số của CLABSI (số ngày catheter) rồi nhân 1000 là ra một con số
   không có đơn vị nào cả — mà vẫn trông như một tỷ lệ hợp lý. Xem `HAI_LOC_SQL`.

6. `chieu_tot` QUYẾT ĐỊNH DẤU CỦA PHÉP SO. THAP_TOT thì đạt là `≤ ngưỡng`;
   CAO_TOT (vệ sinh tay) thì đạt là `≥ ngưỡng`. Viết một chiều cho cả bảng thì
   87,7% tuân thủ vệ sinh tay bị báo đỏ.

7. FK LỆCH TÊN: `fact_su_co_y_khoa.ma_trang_thai_RCA` trỏ
   `dim_trang_thai_rca.ma_trang_thai`. Viết `ON r.ma_trang_thai_rca = f.…` là join
   vào cột không tồn tại. Và SQL phải viết CHỮ THƯỜNG KHÔNG NHÁY KÉP
   (`f.ma_trang_thai_rca`) — Trino trả tên cột đã hạ chữ thường, bọc nháy kép mới
   là thứ làm hỏng câu (cùng bài học `ma_nhom_ABC` bên M07).
"""

from typing import Any

from app.core.database import Database
from app.core.sources import ChatLuongSources

# Mã đơn vị ảo cho phần chấm ở CẤP VIỆN. Chuỗi thật trong dữ liệu, không phải
# NULL và không phải -1 như công thức KPI của spec viết (cột là varchar mã khoa).
TOAN_VIEN = "TOAN_VIEN"

# Loại kỳ. 83 tiêu chí chấm theo QUÝ, KSNK theo THÁNG — hai nghiệp vụ, hai nhịp.
KY_QUY, KY_THANG = "QUY", "THANG"

# Thang điểm của chỉ tiêu KSNK. HARD-CODE Ở ĐÂY LÀ CÓ LÝ DO — và là một khoảng
# trống của spec, không phải lựa chọn: `dim_chi_tieu_ksnk` KHÔNG có cột thang
# điểm, trong khi `dim_tieu_chi_chat_luong` thì có (`diem_toi_da`). Cột
# `diem_danh_gia` của KSNK trong mẫu file import chạy 3.0–5.0 nên thang là 5.
# Khi phòng KSNK đổi thang, đây là chỗ DUY NHẤT phải sửa — và lúc đó nên thêm hẳn
# cột vào dim, đừng sửa hằng số này.
DIEM_TOI_DA_KSNK = 5

# HAI Rate tổng hợp — chốt với chủ dự án 29/07/2026: gộp nhóm THIET_BI và
# PHAU_THUAT.
#
# THÊM ĐIỀU KIỆN `he_so_quy_doi = 1000` mà bản chốt không nói tới, và đây KHÔNG
# phải thu hẹp phạm vi cho tiện: nó là bẫy #5. Mẫu số của SSI là SỐ CA PHẪU THUẬT
# (hệ số 100), còn của CLABSI/CAUTI/VAP là SỐ NGÀY-NGUY CƠ (hệ số 1000). Cộng hai
# thứ đó vào một phép chia rồi nhân 1000 thì con số ra không phải "ca trên 1000
# ngày" mà không phải gì cả. Điều kiện hệ số giữ đúng ý "gộp các nhóm lâm sàng"
# nhưng chỉ gộp những gì CÙNG MỘT ĐƠN VỊ MẪU SỐ.
#
# Hai chỉ tiêu bị loại và lý do KHÁC NHAU:
#   VST (TUAN_THU)  — tử số là số LƯỢT TUÂN THỦ, cộng vào tử số nhiễm khuẩn là vô nghĩa.
#   HAI_CHUNG (CHUNG) — đã LÀ số tổng hợp toàn viện do phòng KSNK tự tính trên
#                       ngày nằm viện; gộp vào là đếm hai lần. Nó vẫn hiện trên
#                       biểu đồ để đối chiếu với con số ta tự gộp.
HAI_NHOM = ("THIET_BI", "PHAU_THUAT")
HAI_HE_SO = 1000
HAI_LOC_SQL = (f"c.nhom_chi_tieu IN ({', '.join(repr(x) for x in HAI_NHOM)}) "
               f"AND c.he_so_quy_doi = {HAI_HE_SO}")

# Ngưỡng cảnh báo của card HAI Rate (ca/1000 ngày-nguy cơ). Theo spec: WHO khuyến
# cáo duy trì dưới 5. Đây là ngưỡng của CON SỐ TỔNG HỢP, khác ngưỡng của từng chỉ
# tiêu (nằm trong `dim_chi_tieu_ksnk`) — đừng lấy cái này áp cho từng chỉ tiêu.
HAI_NGUONG_TONG_HOP = 5.0

# Ngưỡng áp dụng cho một dòng giám sát: bên gửi ghi rõ thì theo bên gửi, không thì
# lùi về ngưỡng nội bộ của bệnh viện, cuối cùng mới tới khuyến cáo WHO.
#
# `coalesce` phải đặt NGOÀI hàm gộp (`max(g.nguong_ap_dung)`, không phải
# `max(coalesce(...))`): chỉ tiêu chưa có dòng giám sát nào trong kỳ thì hàm gộp
# trả NULL, và nếu coalesce nằm trong đó thì cả ngưỡng dim cũng mất theo — đường
# ngưỡng biến khỏi biểu đồ đúng lúc cần nhìn nhất.
NGUONG_SQL = ("coalesce(max(g.nguong_ap_dung), c.nguong_noi_bo, c.nguong_khuyen_cao_who)")

# Cờ của bảng 83 tiêu chí — bẫy #3. Gom vào một hằng để mọi nghiệp vụ lọc GIỐNG
# NHAU: card báo TB 4.2 mà bảng drill-down tính ra 4.0 thì cả hai đều mất tin cậy.
CO_HIEU_LUC_SQL = "coalesce(f.ban_ghi_hieu_luc, true)"
CO_DU_LIEU_SQL = "coalesce(f.co_du_lieu, true)"
DIEM_HOP_LE_SQL = f"{CO_HIEU_LUC_SQL} AND {CO_DU_LIEU_SQL} AND f.diem_danh_gia IS NOT NULL"


class BaseChatLuongRepository:
    def __init__(self, db: Database, sources: ChatLuongSources):
        self.db = db
        self.silver = sources.silver

    def _q(self, sql: str, fallback: Any):
        """Chạy SQL, nuốt lỗi → `fallback`.

        QUY ƯỚC QUAN TRỌNG dùng khắp module (giống hệt m03/m04/m07): gọi với
        `fallback=None` để PHÂN BIỆT hai chuyện mà HTTP 200 không nói ra:
            None  → không đọc được (Trino tắt / bảng chưa tạo / SQL sai)
            []    → đọc được, nhưng không có dòng nào
        Service dựa vào đó để hiện "chưa đọc được kho dữ liệu" thay vì bịa số 0.
        """
        return self.db.query_or(sql, fallback)

    # ── Tên bảng & biểu thức thời gian ───────────────────────────────────────
    def t(self, name: str) -> str:
        """Tên bảng silver đủ catalog.schema (đọc từ HDOS_SILVER_SCHEMA)."""
        return self.silver.table(name)

    def ts(self, col: str) -> str:
        """Biểu thức timestamp của một cột thời gian silver.

        Đi qua Source.ts() chứ không dùng thẳng tên cột: nguồn trỏ sang mart
        varchar thì cột time_* là chuỗi ISO và phải from_iso8601_timestamp trước
        khi date()/date_trunc().
        """
        return self.silver.ts(col)

    def bay_gio(self) -> str:
        """Biểu thức "bây giờ" CÙNG KIỂU với cột thời gian của nguồn.

        Trino đòi hai vế của phép so cùng kiểu: cột timestamp thật (iceberg) là
        timestamp KHÔNG zone → `localtimestamp`; nguồn varchar đi qua
        from_iso8601_timestamp lại ra timestamp CÓ zone → `current_timestamp`.
        Trộn nhầm là lỗi kiểu, cả câu hỏng chứ không phải lệch số.
        """
        return "current_timestamp" if self.silver.time_is_varchar else "localtimestamp"

    # ── Kỳ đánh giá ──────────────────────────────────────────────────────────
    def cte_ky(self, fact: str, loai_ky: str) -> str:
        """CTE `ky`: các kỳ CÓ DỮ LIỆU trong `fact`, đánh số từ mới nhất.

        `rn = 1` là kỳ hiện hành, `rn = 2` là kỳ liền trước — đó là cách module
        này trả lời "▲ so với quý trước" mà KHÔNG cần cột `id_ky_truoc` trong dim
        (chốt với chủ dự án 29/07/2026): thứ tự suy từ (nam, so_ky) thì không bao
        giờ lệch với dữ liệu, còn một cột do bên gửi điền thì có thể.

        LỌC THEO KỲ CÓ DỮ LIỆU, không lấy thẳng kỳ mới nhất của dim: danh mục
        thường được khai trước cả năm, nên kỳ mới nhất trong dim có thể là kỳ chưa
        ai nộp số — lúc đó cả màn hình ra 0 mà trông như "chất lượng tụt".
        """
        return (
            f"ky AS ("
            f"  SELECT k.ma_ky, k.ten_ky, k.loai_ky, k.nam, k.so_ky, "
            f"         row_number() OVER (ORDER BY k.nam DESC, k.so_ky DESC) AS rn "
            f"  FROM {self.t('dim_ky_danh_gia')} k "
            f"  WHERE k.loai_ky = '{loai_ky}' "
            f"    AND k.ma_ky IN (SELECT DISTINCT ma_ky FROM {self.t(fact)})"
            f")"
        )

    def ky_hien_hanh(self, fact: str, loai_ky: str) -> dict | None:
        """Kỳ hiện hành ({ma_ky, ten_ky}). None nếu chưa đọc được / chưa có dữ liệu."""
        rows = self._q(
            f"WITH {self.cte_ky(fact, loai_ky)} "
            f"SELECT ma_ky, ten_ky FROM ky WHERE rn = 1", None)
        return rows[0] if rows else None

    def ten_ky(self, ma_ky: str) -> str | None:
        """Nhãn hiển thị của một mã kỳ ('2026-Q2' → 'Quý 2/2026').

        Cần vì có nghiệp vụ gộp bỏ mất cột kỳ khỏi kết quả (biểu đồ KSNK gộp theo
        chỉ tiêu). Trả mã kỳ thô lên giao diện thay cho tên là để lộ khoá kỹ thuật
        ra chỗ người dùng đọc — và hai màn hình cạnh nhau sẽ gọi cùng một kỳ bằng
        hai cái tên khác nhau.
        """
        rows = self._q(
            f"SELECT ten_ky FROM {self.t('dim_ky_danh_gia')} "
            f"WHERE ma_ky = '{ma_ky}' LIMIT 1", None)
        return rows[0]["ten_ky"] if rows else None

    def ky_hop_le(self, ma_ky: str) -> bool:
        """`ma_ky` do người dùng chọn có tồn tại trong danh mục không.

        Kiểm TRƯỚC khi ghép vào WHERE, thay vì tin vào `safe_str`: escape nháy đơn
        chặn được SQL injection nhưng không chặn được việc người dùng dán một mã
        kỳ không tồn tại rồi thấy bảng rỗng mà không hiểu vì sao. Service dựa vào
        kết quả này để lùi về kỳ hiện hành và nói rõ trên nhãn.
        """
        rows = self._q(
            f"SELECT 1 AS x FROM {self.t('dim_ky_danh_gia')} "
            f"WHERE ma_ky = '{ma_ky}' LIMIT 1", None)
        return bool(rows)

    # ── Tháng neo của sổ sự cố ───────────────────────────────────────────────
    #
    # Sự cố KHÔNG gắn `ma_ky` (spec cố ý: sự cố ghi nhận theo thời điểm, không
    # theo kỳ nộp báo cáo), nên nó neo theo THÁNG CỦA MỐC GHI NHẬN MỚI NHẤT —
    # không dùng chung `cte_ky` được.
    def _thang_neo_sql(self) -> str:
        return (f"(SELECT date_trunc('month', max({self.ts('time_ghi_nhan_su_co')})) "
                f"FROM {self.t('fact_su_co_y_khoa')})")

    def _trong_thang_sql(self, thang: str | None = None, alias: str = "f") -> str:
        """Fragment điều kiện: sự cố ghi nhận trong `thang` ('2026-07'), mặc định
        là tháng neo."""
        moc = self.ts(f"{alias}.time_ghi_nhan_su_co")
        if thang:
            return f"date_trunc('month', {moc}) = date_trunc('month', DATE '{thang}-01')"
        return f"date_trunc('month', {moc}) = {self._thang_neo_sql()}"

    def thang_neo(self) -> str | None:
        """Tháng neo dạng '2026-07'. None nếu chưa đọc được / bảng rỗng."""
        rows = self._q(
            f"SELECT format_datetime(max({self.ts('time_ghi_nhan_su_co')}), 'yyyy-MM') AS m "
            f"FROM {self.t('fact_su_co_y_khoa')}", None)
        return rows[0]["m"] if rows and rows[0]["m"] else None
