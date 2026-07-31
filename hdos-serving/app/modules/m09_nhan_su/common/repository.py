"""Base repository dùng chung cho mọi nghiệp vụ m09 (nhân sự & credentialing).

Giữ `db` (nguồn thực thi), nguồn dữ liệu, và các TRUY VẤN NỀN mà nhiều nghiệp vụ
cùng cần. Repository của từng nghiệp vụ kế thừa class này rồi chỉ thêm câu riêng.

MỘT NGUỒN DUY NHẤT: `silver` — luồng ingest của ta (xem `NhanSuSources`).

SÁU CÁI BẪY CỦA DỮ LIỆU NHÂN SỰ — đừng lặp lại:

1. HAI MỐC NEO KHÁC NHAU TRÊN CÙNG MỘT MÀN HÌNH, và đây là điều quan trọng nhất
   phải hiểu về module này:

       KPI · CME · lịch trực  → neo theo KỲ MỚI NHẤT CÓ DỮ LIỆU (max thang_key /
                                max ngay_key), cùng quy ước m03/m04/m06/m07/m10
       hạn chứng chỉ          → neo theo `current_date`, KHÔNG theo dữ liệu

   Lý do khác nhau: "còn bao nhiêu ngày nữa hết hạn" chỉ có nghĩa so với HÔM NAY.
   Neo nó theo tháng mới nhất của fact thì mỗi lần ingest chậm một tháng là cả
   danh sách cảnh báo lùi theo, và một chứng chỉ đã hết hạn thật vẫn hiện "còn
   28 ngày". Ngược lại, neo KPI theo `current_date` thì ngày nào ingest chưa chạy
   là màn hình trắng — đúng cái bẫy m06 ghi lại. Mỗi bên một mốc, và NHÃN PHẢI
   NÓI RA mốc của mình.

2. `dim_chung_chi_hanh_nghe` LÀ MỘT DÒNG MỘT TỜ CHỨNG CHỈ, không phải một dòng
   một người — trung bình 2 tờ/người trên bộ seed. Mọi phép đếm NGƯỜI phải
   `count(DISTINCT ma_nhan_vien)`; `count(*)` cho ra số tờ giấy và thẻ "4 nhân sự
   sắp hết hạn CCHN" thành 9 mà không ai hiểu tại sao. Cùng loại bẫy
   `fact_bed_stay` của M02 (5,2 dòng/bệnh nhân).

3. `ngay_het_han IS NULL` = VÔ THỜI HẠN, KHÔNG phải quá hạn. Phải loại khỏi mọi
   phép so ngày, nếu không `date_diff(NULL)` ra NULL rồi lọt vào nhánh "< 0" tuỳ
   cách viết điều kiện — và một chứng chỉ vĩnh viễn bị báo đỏ.

4. `co_con_hieu_luc` KHÔNG SUY RA ĐƯỢC TỪ NGÀY. Nó là cờ THU HỒI / ĐÌNH CHỈ:
   chứng chỉ còn hạn tới 2030 vẫn có thể đã bị thu hồi. Danh sách "còn hiệu lực"
   phải lọc CẢ HAI (còn hạn VÀ chưa thu hồi); ngược lại thẻ cảnh báo 90 ngày chỉ
   xét NGÀY — tờ đã thu hồi thì không còn gì để đi gia hạn.

5. `kpi_muc_tieu` LÀ CỘT, không phải hằng 100. Khối hỗ trợ (kế toán viện phí,
   giám định BHYT) có mục tiêu 95. Chia cho 100 cứng là làm sai đúng những người
   có mục tiêu riêng, và sai theo hướng có lợi nên không ai để ý.

6. HAI PHÉP ĐẾM "SẮP HẾT HẠN" KHÁC NHAU, cố ý:
       thẻ KPI (card 4)      → CHỈ loại CCHN, đếm NGƯỜI
       tab Credentialing     → MỌI loại chứng chỉ, liệt kê TỪNG TỜ
   Spec viết vậy: thẻ tổng quan nói về giấy phép hành nghề (thiếu nó là không
   được khám bệnh), còn tab chi tiết quản lý toàn bộ hồ sơ chứng chỉ. Vì thế số
   trên thẻ NHỎ HƠN số dòng của tab, một cách có chủ ý — đừng "sửa cho khớp".
"""

from typing import Any

from app.core.database import Database
from app.core.sources import NhanSuSources

# Cửa sổ cảnh báo hết hạn, theo spec. Đặt ở đây (không rải trong service) để nhãn
# "90 ngày" trên thẻ và điều kiện lọc của tab chi tiết không bao giờ nói hai số.
NGUONG_CANH_BAO_NGAY = 90

# Ngưỡng màu CME theo spec: đỏ < 50% · vàng 50–99% · xanh ≥ 100%.
CME_NGUONG_DO = 50.0
CME_NGUONG_XANH = 100.0

# Ánh xạ VAI TRÒ → nhóm chức danh của thẻ "Tổng nhân sự" (spec: BS · ĐD · KTV).
#
# `dim_nhan_vien.vai_tro` có 8 giá trị, trong đó 4 giá trị bắt đầu bằng "BS"
# (điều trị · phẫu thuật · gây mê · đọc) đều là bác sĩ. Hai vai trò khối hỗ trợ
# (kế toán viện phí, giám định BHYT) KHÔNG thuộc nhóm nào — họ là nhân sự của
# viện nhưng không phải nhân sự y tế, nên BS + ĐD + KTV < tổng nhân sự. Đó là
# chênh CÓ THẬT, không phải lỗi cộng: nhãn ghi rõ ba nhóm nào đang được kể tên.
NHOM_BS, NHOM_DD, NHOM_KTV = "BS", "ĐD", "KTV"
VAI_TRO_DIEU_DUONG = "Điều dưỡng"
VAI_TRO_KTV = "KTV"


class BaseNhanSuRepository:
    def __init__(self, db: Database, sources: NhanSuSources):
        self.db = db
        self.sources = sources
        self.silver = sources.silver

    def _q(self, sql: str, fallback: Any):
        """Chạy SQL, nuốt lỗi → `fallback`.

        QUY ƯỚC dùng khắp module (giống hệt m03/m04/m06/m07/m10): gọi với
        `fallback=None` để PHÂN BIỆT hai chuyện mà HTTP 200 không nói ra:
            None  → không đọc được (Trino tắt / bảng chưa tạo / SQL sai)
            []    → đọc được, nhưng không có dòng nào
        Service dựa vào đó để hiện "chưa đọc được kho dữ liệu" thay vì bịa số 0.
        """
        return self.db.query_or(sql, fallback)

    def t(self, name: str) -> str:
        """Tên bảng silver đủ catalog.schema (đọc từ HDOS_SILVER_SCHEMA)."""
        return self.silver.table(name)

    def _one(self, sql: str) -> dict | None:
        """Chạy câu trả về đúng 1 dòng. None khi không đọc được."""
        rows = self._q(sql, None)
        return rows[0] if rows else None

    # ── Mốc neo ──────────────────────────────────────────────────────────────
    #
    # NEO THEO KỲ MỚI NHẤT CÓ DỮ LIỆU, không theo `current_date` — cùng quy ước
    # m03/m04/m06/m07/m10 và vì cùng lý do: dữ liệu nạp theo lô, kỳ nào ingest
    # chưa chạy thì `current_date` cho ra màn hình trắng và không phân biệt được
    # với "kỳ này thật sự không có ai". Mọi card đọc hai mốc dưới đây đều KÈM NHÃN
    # KỲ trong `trend`, nên số cũ hiện ra không bao giờ bị đọc nhầm là số hôm nay.
    def _thang_moi_sql(self) -> str:
        """Tháng KPI mới nhất (YYYYMM) — mốc của thẻ KPI và bảng giám sát."""
        return f"(SELECT max(thang_key) FROM {self.t('fact_kpi_van_hanh')})"

    def _thang_cme_moi_sql(self) -> str:
        """Tháng CME mới nhất. TÁCH KHỎI mốc KPI, không dùng chung: CME là số tích
        luỹ nộp theo chu kỳ 2 năm còn KPI chốt hằng tháng, nên hai bảng lệch kỳ là
        chuyện bình thường. Ép chung một mốc thì tháng nào CME chưa nộp là cả cột
        CME của bảng giám sát rỗng, trong khi số cũ vẫn còn nguyên giá trị."""
        return f"(SELECT max(thang_key) FROM {self.t('fact_cme_tich_luy')})"

    def _ngay_truc_moi_sql(self) -> str:
        """Ngày có lịch trực mới nhất (YYYYMMDD) — mốc của thẻ "Thiếu ca trực"."""
        return f"(SELECT max(ngay_key) FROM {self.t('fact_ca_truc_khoa_ngay')})"

    # ── Fragment SQL dùng lại ────────────────────────────────────────────────
    def _con_lai_sql(self, col: str = "c.ngay_het_han") -> str:
        """Số ngày còn lại tới hạn, tính TRONG SQL.

        `date_diff` chứ không trừ ở Python: cột là DATE của kho, đem về Python
        trừ cho `date.today()` của máy ứng dụng là trộn múi giờ container (UTC)
        vào một phép so ngày của dữ liệu giờ VN — lệch đúng một ngày quanh nửa
        đêm, và chỉ sai vào đúng lúc không ai ngồi xem.
        """
        return f"date_diff('day', current_date, {col})"

    def _nhom_chuc_danh_sql(self, col: str = "n.vai_tro") -> str:
        """CASE vai trò → nhóm chức danh (BS · ĐD · KTV · khác). Xem `NHOM_BS`."""
        return (
            f"CASE WHEN {col} LIKE 'BS%' THEN '{NHOM_BS}' "
            f"     WHEN {col} = '{VAI_TRO_DIEU_DUONG}' THEN '{NHOM_DD}' "
            f"     WHEN {col} = '{VAI_TRO_KTV}' THEN '{NHOM_KTV}' "
            f"     ELSE 'Khác' END"
        )

    # ── Truy vấn nền (nhiều nghiệp vụ dùng) ──────────────────────────────────
    def tong_nhan_su(self) -> list[dict] | None:
        """Sĩ số theo nhóm chức danh — MẪU SỐ của mọi tỷ lệ trên màn hình.

        ĐẾM TRÊN `dim_nhan_vien`, KHÔNG trên `fact_kpi_van_hanh`: fact chỉ có
        người được chấm KPI trong kỳ, mà người mới vào hoặc đang nghỉ dài có thể
        không có dòng nào. Lấy fact làm mẫu số thì tỷ lệ "% lực lượng nghỉ phép"
        có mẫu số co lại đúng bằng phần đang nghỉ — chỉ số tự triệt tiêu chính nó.
        """
        return self._q(
            f"SELECT {self._nhom_chuc_danh_sql()} AS nhom, "
            f"       CAST(count(*) AS integer) AS so_nguoi "
            f"FROM {self.t('dim_nhan_vien')} n "
            f"GROUP BY {self._nhom_chuc_danh_sql()}", None)

    def trang_thai_ky_moi(self) -> list[dict] | None:
        """Phân bố trạng thái làm việc ở THÁNG KPI MỚI NHẤT, kèm cờ vắng mặt.

        ĐẾM VẮNG MẶT BẰNG CỜ `la_vang_mat` CỦA DIM, không bằng danh sách chuỗi
        trong code: "Đào tạo (CME)" và "Công tác" trông như vắng mặt nhưng người
        đó vẫn đang làm việc cho viện (xem `dim_trang_thai_lam_viec`). Gói quy ước
        vào dữ liệu thì đổi quy ước là sửa một dòng dim, không phải đi tìm mọi chỗ
        hardcode.
        """
        return self._q(
            # `thang_key` TRẢ KÈM (gom vào GROUP BY, không hỏi thêm câu nữa) để
            # service gắn được nhãn kỳ lên card. Card nào đọc mốc neo cũng phải
            # nói ra mốc của mình — xem bẫy #1 ở docstring module.
            f"SELECT CAST(k.thang_key AS integer) AS thang_key, "
            f"       t.ma_trang_thai, t.ten_trang_thai, "
            f"       coalesce(t.la_vang_mat, false) AS la_vang_mat, "
            f"       CAST(count(DISTINCT k.ma_nhan_vien) AS integer) AS so_nguoi "
            f"FROM {self.t('fact_kpi_van_hanh')} k "
            f"JOIN {self.t('dim_trang_thai_lam_viec')} t "
            f"     ON t.ma_trang_thai = k.ma_trang_thai_hoat_dong "
            f"WHERE k.thang_key = {self._thang_moi_sql()} "
            f"GROUP BY k.thang_key, t.ma_trang_thai, t.ten_trang_thai, t.la_vang_mat "
            f"ORDER BY 5 DESC", None)

    def cchn_sap_het_han(self) -> dict | None:
        """Số NGƯỜI có CCHN hết hạn trong `NGUONG_CANH_BAO_NGAY` ngày — thẻ card 4.

        CHỈ LOẠI 'CCHN', và đếm DISTINCT NGƯỜI (bẫy #2 và #6 ở docstring module).
        Cửa sổ là [hôm nay, hôm nay + 90] — chứng chỉ ĐÃ quá hạn không nằm trong
        đây; nó tệ hơn "sắp hết hạn" và được đếm riêng ở `qua_han` để nhãn nói
        được cả hai mà không trộn hai nhóm vào một con số.
        """
        con_lai = self._con_lai_sql()
        return self._one(
            f"SELECT CAST(count(DISTINCT CASE WHEN {con_lai} BETWEEN 0 "
            f"                                 AND {NGUONG_CANH_BAO_NGAY} "
            f"                                THEN c.ma_nhan_vien END) AS integer) "
            f"            AS sap_het_han, "
            f"       CAST(count(DISTINCT CASE WHEN {con_lai} < 0 "
            f"                                THEN c.ma_nhan_vien END) AS integer) "
            f"            AS qua_han "
            f"FROM {self.t('dim_chung_chi_hanh_nghe')} c "
            f"WHERE c.ma_loai_chung_chi = 'CCHN' "
            f"  AND c.ngay_het_han IS NOT NULL "        # NULL = vô thời hạn (bẫy #3)
            f"  AND coalesce(c.co_con_hieu_luc, true)")  # tờ đã thu hồi: khỏi gia hạn

    def thieu_ca_truc(self) -> list[dict] | None:
        """Các ca trực CÒN THIẾU NGƯỜI trong NGÀY MỚI NHẤT có lịch.

        Lọc `so_thieu > 0` tại đây chứ không ở tầng ingest: `so_thieu` âm nghĩa là
        phân công THỪA người — chuyện có thật, và bảng nguồn cố ý giữ nguyên dấu
        (xem TABLE_SPECS). Chỉ tầng đọc mới biết mình đang hỏi "thiếu" hay "lệch".
        """
        return self._q(
            f"SELECT p.ma_phong_ban, p.ten_phong_ban, "
            f"       ct.ma_ca_truc, ca.ten_ca, "
            f"       CAST(ct.so_dinh_bien AS integer) AS so_dinh_bien, "
            f"       CAST(ct.so_da_phan_cong AS integer) AS so_da_phan_cong, "
            f"       CAST(ct.so_thieu AS integer) AS so_thieu, "
            f"       CAST(ct.ngay_key AS integer) AS ngay_key "
            f"FROM {self.t('fact_ca_truc_khoa_ngay')} ct "
            f"JOIN {self.t('dim_phong_ban')} p ON p.ma_phong_ban = ct.ma_phong_ban "
            f"LEFT JOIN {self.t('dim_ca_truc')} ca ON ca.ma_ca_truc = ct.ma_ca_truc "
            f"WHERE ct.ngay_key = {self._ngay_truc_moi_sql()} "
            f"  AND ct.so_thieu > 0 "
            f"ORDER BY ct.so_thieu DESC, p.ten_phong_ban, ct.ma_ca_truc", None)
