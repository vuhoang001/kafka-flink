"""Base repository dùng chung cho mọi nghiệp vụ m06 (tài chính).

Giữ `db` (nguồn thực thi), nguồn dữ liệu, và các FRAGMENT SQL lặp lại. Repository
của từng nghiệp vụ kế thừa class này rồi chỉ thêm câu query riêng.

MỘT NGUỒN DUY NHẤT: `silver` — luồng ingest của ta. Mart doanh thu của partner đã
bị gỡ khỏi module này (xem `TaiChinhSources`).

TÁM CÁI BẪY CỦA DỮ LIỆU TÀI CHÍNH — đừng lặp lại:

1. `fact_thu_ngan` LÀ NGUỒN DOANH THU DUY NHẤT, và chỉ những dòng có
   `la_doanh_thu`. `fact_chi_dinh_dich_vu` là CHI PHÍ PHÁT SINH (billed) — chính
   spec ghi "CHƯA phải doanh thu". Cộng hai bảng là đếm hai lần cùng một đồng
   tiền; chênh giữa chúng mới là thứ card RPA nói tới.

2. `la_doanh_thu` KIỂU BOOLEAN. Viết `WHERE f.la_doanh_thu`, KHÔNG `= 1` — Trino
   không so boolean với số nguyên, cả câu hỏng chứ không phải lệch số. (Tầng
   silver dự phòng của Executive Dashboard từng viết `= 1` khi bảng còn chưa tồn
   tại; đã sửa cùng đợt này.)

3. NĂM CỘT TIỀN CÓ QUAN HỆ, đừng cộng bừa:
       thanh_tien = bhyt_tra + bn_tra ;  bn_tra = bncct + bntt
   Cộng cả năm cột là đếm phần bệnh nhân ba lần.

4. KẾ HOẠCH CHỈ CÓ CẤP THÁNG. `fact_ke_hoach_doanh_thu.thang_key` là YYYYMM và
   KHÔNG join thẳng `dim_date` được (dim đó khoá theo NGÀY). Kế hoạch ngày phải
   SUY RA bằng cách chia đều cho số ngày trong tháng — đúng như spec ghi, và đó
   là lý do card "% kế hoạch ngày" là một phép xấp xỉ, không phải con số Phòng
   TCKT giao.

5. `dim_time` CHỈ CÓ 24 DÒNG HH00. Fact ghi `time_key` đã quy về giờ tròn; join
   bằng phút khác 0 là hụt dòng và biểu đồ theo giờ mất cột, im lặng.

6. BA NHÓM CHỈ SỐ NEO THEO BA MỐC KHÁC NHAU — điều quan trọng nhất của module:
       doanh thu     → HÔM NAY (`current_date`, cùng mốc Executive Dashboard)
       chu kỳ RCM    → THÁNG mới nhất CÓ hồ sơ (clean claim · denial · A/R)
       sai lệch RPA  → NGÀY ĐỐI SOÁT mới nhất (`time_doi_soat`)
   Ba nghiệp vụ chạy theo ba nhịp (thu ngân realtime · BHXH trả lời hàng tuần ·
   RPA quét hằng ngày), nên MỖI CARD MANG NHÃN MỐC RIÊNG thay vì một nhãn chung.
   Riêng doanh thu KHÔNG còn neo theo `max(date_key)` — xem khối bình luận dài ở
   `ngay_bao_cao()`: hôm nay chưa ingest thì card ra 0 chứ không mượn số hôm qua.

7. `so_tien_rui_ro` CHỈ CÓ NGHĨA KHI `kq_ra_soat <> 'OK'` (spec). Cộng trần cả
   cột là cộng thêm giá trị sót lại của những hồ sơ đã sửa xong.

8. CỘT VIẾT HOA. `loi_RPA`, `ma_benh_ICD10`, `ma_trang_thai_BHYT`,
   `time_BHXH_tra_ket_qua` giữ hoa theo spec, nhưng Trino TRẢ TÊN ĐÃ HẠ CHỮ
   THƯỜNG — SQL phải viết `f.loi_rpa`, `f.time_bhxh_tra_ket_qua`… KHÔNG bọc nháy
   kép (bọc mới là thứ làm hỏng câu; cùng bài học `ma_nhom_ABC` bên M07).
"""

from typing import Any

from app.core.database import Database
from app.core.sources import TaiChinhSources
from app.shared import gold

# Bốn loại phiếu thu. Chỉ loại đầu ghi nhận doanh thu — ba loại còn lại là tiền
# bệnh nhân đưa vào / lấy ra, không phải tiền dịch vụ.
PHIEU_THU_TIEN = "Thu tiền"
LOAI_PHIEU = (PHIEU_THU_TIEN, "Tạm ứng", "Hoàn ứng", "Miễn giảm")

# Điều kiện DOANH THU — bẫy #1 và #2 gói vào một hằng để mọi nghiệp vụ lọc GIỐNG
# NHAU. Card báo 14,3 triệu mà biểu đồ cạnh nó cộng ra 18 triệu thì cả hai đều mất
# tin cậy, và đó đúng là chuyện xảy ra khi mỗi endpoint tự viết điều kiện lọc.
DOANH_THU_SQL = "f.la_doanh_thu"

# Kết quả rà soát nội bộ của RPA. "OK" = hồ sơ sạch; khác OK là có tiền rủi ro.
KQ_OK = "OK"
# Trạng thái hồ sơ BHYT (khoá của `dim_trang_thai_hs_bhyt`).
TT_CHAP_NHAN, TT_TU_CHOI, TT_CHUA_GUI = "CHAP_NHAN", "TU_CHOI", "CHUA_GUI"

# Mục tiêu của 3 card chu kỳ doanh thu, theo spec. Đặt ở đây (không rải trong
# service) để nhãn "≥95%" trên card và ngưỡng tô màu không bao giờ nói hai số.
MUC_TIEU_CLEAN_CLAIM = 95.0     # %, càng CAO càng tốt
MUC_TIEU_DENIAL = 5.0           # %, càng THẤP càng tốt
MUC_TIEU_DAYS_AR = 45           # ngày, càng THẤP càng tốt


class BaseTaiChinhRepository:
    def __init__(self, db: Database, sources: TaiChinhSources):
        self.db = db
        # GIỮ NGUYÊN CẢ BỘ NGUỒN, không chỉ `silver`. Cần cho `/kpis/detail`: nó
        # dựng lại repository của chính nghiệp vụ đứng sau từng card
        # (`RevenueDetailRepository`, `BillingAlertsRepository`…) thay vì chép câu
        # SQL của họ sang. Chép là cách nhanh nhất để drill-down đếm một kiểu còn
        # card đếm một kiểu — đúng bẫy `LOC` bên M07 ghi lại.
        self.sources = sources
        self.silver = sources.silver

    def _q(self, sql: str, fallback: Any):
        """Chạy SQL, nuốt lỗi → `fallback`.

        QUY ƯỚC dùng khắp module (giống hệt m03/m04/m07/m10): gọi với
        `fallback=None` để PHÂN BIỆT hai chuyện mà HTTP 200 không nói ra:
            None  → không đọc được (Trino tắt / bảng chưa tạo / SQL sai)
            []    → đọc được, nhưng không có dòng nào
        Service dựa vào đó để hiện "chưa đọc được kho dữ liệu" thay vì bịa số 0.
        """
        return self.db.query_or(sql, fallback)

    def t(self, name: str) -> str:
        """Tên bảng silver đủ catalog.schema (đọc từ HDOS_SILVER_SCHEMA)."""
        return self.silver.table(name)

    def ts(self, col: str) -> str:
        """Biểu thức timestamp của một cột thời gian silver.

        Đi qua `Source.ts()` chứ không dùng thẳng tên cột: nguồn trỏ sang mart
        varchar thì cột time_* là chuỗi ISO và phải from_iso8601_timestamp trước
        khi date()/date_diff().
        """
        return self.silver.ts(col)

    def bay_gio(self) -> str:
        """Biểu thức "bây giờ" CÙNG KIỂU với cột thời gian của nguồn (xem m10)."""
        return "current_timestamp" if self.silver.time_is_varchar else "localtimestamp"

    def cot_bh_tu(self, alias: str = "f") -> str:
        """Biểu thức cột `bh_tu_tra`, hoặc NULL khi bảng chưa có cột đó.

        ⚠️ PHẢI HỎI TRƯỚC KHI NHẮC TÊN CỘT NÀY. `bh_tu_tra` tách khỏi `bhyt_tra`
        03/08/2026 (quỹ BHYT ≠ bảo hiểm tư nhân) nên nó CHỈ tồn tại sau khi luồng
        ingest của ta ghi lần đầu, và KHÔNG BAO GIỜ có trong dữ liệu đối tác. Nhắc
        tên cột chưa tồn tại là Trino hỏng cả câu ngay ở bước phân giải tên —
        `coalesce` không cứu — rồi `query_or` nuốt lỗi và endpoint lặng lẽ trả rỗng.
        """
        if gold.co_cot(self.db, self.silver, "fact_thu_ngan", "bh_tu_tra"):
            return f"coalesce({alias}.bh_tu_tra, 0)"
        return "CAST(NULL AS double)"

    # ── Mốc neo của phần DOANH THU ───────────────────────────────────────────
    #
    # NGÀY BÁO CÁO = HÔM NAY (`current_date`), CÙNG MỘT MỐC VỚI EXECUTIVE DASHBOARD.
    #
    # Trước đây neo theo `max(date_key)` — ngày mới nhất CÓ phiếu thu — với lập luận
    # "card luôn kèm nhãn ngày trong `trend` nên số cũ không phải nói dối". Lập luận
    # đó không đứng được trên thực tế: nhãn ngày nằm ở dòng chữ nhỏ, còn con số nằm
    # dưới chữ "Doanh thu hôm nay" cỡ lớn — người đọc đọc số trước. Hệ quả đã xảy ra
    # đúng như vậy: hôm nay chưa ingest, Executive Dashboard hiện 0 (đúng) còn M06
    # hiện doanh thu của ngày gần nhất, hai màn nói hai con số trên cùng một hệ thống.
    #
    # Nay chưa nạp thì M06 ra 0 / rỗng — đó là TÍN HIỆU INGEST CHƯA CHẠY, không phải
    # lỗi hiển thị. Cùng lập luận và cùng câu chữ với `_ngay_bao_cao_silver` của m01
    # và khối "MỐC THỜI GIAN" đầu `dashboard/common/repository.py`.
    #
    # ⚠️ `current_date` LẤY THEO TIMEZONE SESSION của Trino, luôn Asia/Ho_Chi_Minh
    # (`TRINO_TIMEZONE` trong `app/shared/trino_client.py`) — khớp giờ VN nằm trong
    # các cột `time_*`. KHÔNG thay bằng `date.today()` của Python: máy chủ .60 chạy
    # UTC, từ 00:00–07:00 giờ VN sẽ lọc nhầm sang ngày hôm trước.
    #
    # ⚠️ Hỏi Trino chứ không tính ở Python còn vì một lý do nữa: giữ được sự khác
    # nhau giữa "Trino không đọc được" (None) và "hôm nay chưa có đồng nào" (0 dòng).
    # Tính ngày ở Python thì hàm này không bao giờ trả None, và mọi card sẽ báo "chưa
    # có dữ liệu" ngay cả khi kho dữ liệu đang tắt.
    def _ngay_hom_nay_sql(self) -> str:
        """Hôm nay dạng khoá YYYYMMDD kiểu int — GIỐNG HỆT `_date_key` của Executive
        Dashboard, để hai màn không bao giờ quy đổi ngày theo hai cách."""
        return "CAST(format_datetime(current_date, 'yyyyMMdd') AS integer)"

    def ngay_bao_cao(self) -> int | None:
        """Ngày báo cáo dạng YYYYMMDD = HÔM NAY. None nếu chưa đọc được kho dữ liệu.

        KHÔNG chạm vào `fact_thu_ngan`: mốc neo không còn phụ thuộc dữ liệu có gì.
        Câu này vì thế cũng là phép thử "Trino còn sống không" cho cả module.
        """
        rows = self._q(f"SELECT {self._ngay_hom_nay_sql()} AS d", None)
        return int(rows[0]["d"]) if rows and rows[0]["d"] else None

    @staticmethod
    def thang_cua(ngay_key: int) -> int:
        """YYYYMMDD → YYYYMM. Khoá tháng của `fact_ke_hoach_doanh_thu` (bẫy #4)."""
        return ngay_key // 100

    # ── Mốc neo của phần RPA ─────────────────────────────────────────────────
    def ngay_doi_soat_moi(self) -> str | None:
        """Ngày đối soát mới nhất CÓ LỖI RPA ('2026-07-27').

        ĐẶT Ở BASE, KHÔNG Ở FEATURE, và đây không phải chuyện gọn code: card "Sai
        lệch RPA phát hiện" và bảng `/billing-alerts` mà card đó mở ra PHẢI neo vào
        cùng một ngày, nếu không card báo 0 đồng trong khi bảng liệt kê ba hồ sơ.
        Đã xảy ra đúng như vậy khi hai bên tự định nghĩa mốc neo: card lấy
        `max(time_doi_soat)` bất kỳ (rơi vào một ngày RPA quét sạch bong) còn bảng
        lấy ngày mới nhất có lỗi.

        Neo theo ngày CÓ LỖI, không theo ngày đối soát bất kỳ: RPA cũng quét những
        ngày không tìm ra gì; neo vào một ngày như thế thì cả card lẫn bảng đều
        rỗng trong khi vẫn còn hồ sơ chưa xử lý của hôm trước.
        """
        rows = self._q(
            f"SELECT CAST(max(date({self.ts('f.time_doi_soat')})) AS varchar) AS d "
            f"FROM {self.t('fact_ra_soat_ho_so_bhyt')} f "
            f"WHERE f.kq_ra_soat <> '{KQ_OK}'", None)
        return rows[0]["d"] if rows and rows[0]["d"] else None

    # ── Hồ sơ BHYT: fragment DÙNG CHUNG cho 2 danh sách ──────────────────────
    #
    # `/billing-alerts` (hồ sơ có lỗi RPA) và `/insurance-claims` (hồ sơ chưa hoàn
    # tất) là HAI LÁT CẮT của cùng một bảng, hiện gần hết cùng một bộ cột. Viết hai
    # câu SELECT riêng là cách nhanh nhất để một bảng hiện tên bệnh còn bảng kia
    # hiện mã bệnh, rồi người dùng tưởng đó là hai loại hồ sơ khác nhau.
    def ho_so_select(self) -> str:
        """Danh sách cột của một dòng hồ sơ BHYT, đã join sang 4 dim.

        ⚠️ Cột viết hoa trong spec (`loi_RPA`, `time_BHXH_tra_ket_qua`) viết CHỮ
        THƯỜNG KHÔNG NHÁY KÉP ở đây — Trino trả tên đã hạ chữ thường (bẫy #8).
        """
        return (
            "SELECT f.ma_ho_so, f.ma_benh_nhan, b.ten_benh_nhan, "
            "       f.ma_phong_ban, coalesce(p.ten_phong_ban, f.ma_phong_ban) AS ten_phong_ban, "
            "       f.ma_benh_chinh, i.ma_benh_icd10_ten AS ten_benh_chinh, "
            "       f.tong_chi, f.bhxh_de_nghi_tt, f.bn_tu_tra, "
            "       f.kq_ra_soat, f.so_tien_rui_ro, f.loi_rpa, f.de_xuat, "
            "       f.lan_nop_dau, f.trang_thai_hien_tai, s.mo_ta_trang_thai, "
            f"       {self.ts('f.time_doi_soat')} AS time_doi_soat, "
            f"       {self.ts('f.time_gui_ho_so')} AS time_gui_ho_so, "
            f"       {self.ts('f.time_bhxh_tra_ket_qua')} AS time_bhxh_tra_ket_qua, "
            # Số ngày hồ sơ đã nằm chờ, tính TRONG SQL vì nó so với "bây giờ" của
            # engine — tính ở Python là so giờ máy ứng dụng với timestamp không
            # zone của dữ liệu, đúng cái bẫy đã ghi ở `bay_gio()`.
            f"       CAST(date_diff('day', {self.ts('f.time_gui_ho_so')}, "
            f"            coalesce({self.ts('f.time_bhxh_tra_ket_qua')}, {self.bay_gio()})) "
            f"            AS integer) AS ngay_cho "
        )

    def ho_so_tu_dau(self, dk: str) -> str:
        """Mệnh đề FROM + 4 LEFT JOIN của bảng hồ sơ BHYT.

        LEFT JOIN hết, không INNER: hồ sơ chưa gán mã bệnh chính, hoặc trạng thái
        chưa có trong danh mục, VẪN phải hiện — đó chính là những dòng cần nhìn
        nhất, mà INNER JOIN thì chúng biến mất không dấu vết.
        """
        return (
            f"FROM {self.t('fact_ra_soat_ho_so_bhyt')} f "
            f"LEFT JOIN {self.t('dim_benh_nhan')} b ON b.ma_benh_nhan = f.ma_benh_nhan "
            f"LEFT JOIN {self.t('dim_phong_ban')} p ON p.ma_phong_ban = f.ma_phong_ban "
            f"LEFT JOIN {self.t('dim_ma_benh_icd10')} i "
            f"       ON i.ma_benh_icd10 = f.ma_benh_chinh "
            f"LEFT JOIN {self.t('dim_trang_thai_hs_bhyt')} s "
            f"       ON s.ma_trang_thai_bhyt = f.trang_thai_hien_tai "
            f"{dk}"
        )

    # ── Kế hoạch doanh thu ───────────────────────────────────────────────────
    def ke_hoach_thang(self, thang_key: int, khoa: str | None = None) -> float | None:
        """Tổng kế hoạch doanh thu của một THÁNG (mọi khoa, hoặc một khoa).

        None nghĩa là CHƯA NHẬP KẾ HOẠCH — khác hẳn 0. Service phải giữ nguyên sự
        khác biệt đó: card hiện "chưa có kế hoạch" thay vì "đạt 0%", vì 0% là một
        khẳng định về hiệu quả tài chính còn NULL là "không biết".
        """
        dk = f"WHERE k.thang_key = {int(thang_key)}"
        if khoa:
            dk += f" AND k.ma_phong_ban = '{khoa}'"
        rows = self._q(
            f"SELECT sum(k.ke_hoach_doanh_thu) AS kh "
            f"FROM {self.t('fact_ke_hoach_doanh_thu')} k {dk}", None)
        return float(rows[0]["kh"]) if rows and rows[0]["kh"] is not None else None
