"""Base repository dùng chung cho mọi nghiệp vụ m03.

Giữ `db` (nguồn thực thi), 2 nguồn dữ liệu, và các FRAGMENT SQL lặp lại. Repository
của từng nghiệp vụ kế thừa class này rồi chỉ thêm câu query riêng.

HAI NGUỒN, ĐỪNG LẪN:
  * `silver` — luồng ingest của ta (`fact_ket_qua_xn`, `fact_cdha`,
    `fact_pacs_storage` + các dim CLS). Giờ là nguồn của TOÀN BỘ M03: mọi widget
    LIS/PACS đọc từ đây.
  * `gold` — mart tổng hợp theo NGÀY của partner (`mart_lab_kpi`,
    `mart_radiology_kpi`). HIỆN KHÔNG NGHIỆP VỤ NÀO DÙNG: hai endpoint
    `*/kpi-daily` đã chuyển sang silver ngày 27/07/2026 vì mart partner đóng băng
    ở 2026-06-03. Giữ lại `self.gold` cùng 2 fragment `_latest`/`_daily` bên dưới
    để nối lại nhanh khi partner đổ tiếp — cả hai đang KHÔNG có caller.

DỊCH SQL SERVER → TRINO. Spec viết bằng T-SQL, chạy thẳng lên Trino là lỗi cú pháp:
    DATEDIFF(MI, a, b)   → date_diff('minute', a, b)
    CAST(x AS date)      → date(x)
    GETDATE()            → current_date
    SELECT TOP 1 …       → … LIMIT 1
    N'Huyết học'         → 'Huyết học'
    COUNT(CASE WHEN p …) → count_if(p)

BA CÁI BẪY CỦA DỮ LIỆU CLS — đừng lặp lại:

1. `fact_ket_qua_xn.ma_xn` trỏ `dim_xet_nghiem.ma_dv_xn` — HAI TÊN KHÁC NHAU cho
   cùng một khoá. Viết `ON x.ma_xn = f.ma_xn` là join vào cột không tồn tại.
   Tương tự `dim_nguong_critical.ma_xn` (bảng đó mới đúng tên `ma_xn`).

2. `fact_cdha` KHÔNG có cột `ma_nhom_dv_cdha` như SQL trong spec viết — cột thật
   tên `ma_modality`, trỏ `dim_nhom_dv_cdha.ma_nhom_dv_cdha`. Bảng silver đã đăng
   ký lên Polaris với tên này rồi, nên code theo cột thật.

3. `dim_trang_thai_cls` DÙNG CHUNG cho XN lẫn CĐHA, phân biệt bằng cột `loai`.
   Join mà quên `loai` thì một mã trạng thái trùng giữa hai loại sẽ nhân đôi dòng.

NGÀY BÁO CÁO — vì sao không dùng thẳng `current_date`:
Spec lọc `CAST(GETDATE() AS date)`, đúng khi HIS bắn realtime. Nhưng luồng ingest
của ta nạp theo lô, và mọi lần trước đây dữ liệu đều dừng ở một ngày cũ hơn hôm
nay (xem cảnh báo trong `app/shared/gold.py`). Lọc cứng theo hôm nay thì cả
dashboard ra 0 mà không ai biết là do "chưa có ca" hay "chưa nạp".
Nên: lọc theo NGÀY MỚI NHẤT CÓ DỮ LIỆU. Khi ingest chạy đều thì ngày đó CHÍNH LÀ
hôm nay và kết quả trùng spec; khi chưa nạp thì vẫn ra số thật của ngày gần nhất,
và service gắn mốc ngày vào nhãn để không ai đọc nhầm thành "hôm nay".

Các chỉ số TỒN ĐỌNG (`t_tra_kq IS NULL`, `t_thuc_hien IS NULL`) thì KHÔNG lọc ngày
— đúng như spec: đó là hàng chờ tại thời điểm hiện tại, ca chỉ định từ hôm qua chưa
trả kết quả vẫn đang tồn.
"""

from typing import Any

from app.core.database import Database
from app.core.sources import ClsSources

# Tên nhóm XN dùng để tách card/serie. Phải khớp ĐÚNG CHỮ với `dim_nhom_xn.ten_nhom_xn`
# bên gửi bơm sang — lệch dấu hoặc hoa/thường là lọc ra rỗng mà không có lỗi nào báo.
NHOM_HUYET_HOC = "Huyết học"
NHOM_SINH_HOA = "Sinh hóa"
NHOM_VI_SINH = "Vi sinh"

# Nhóm CĐHA (dim_nhom_dv_cdha.ten_nhom_dv_cdha) — cùng cảnh báo khớp chữ.
MODALITY_CT = "CT"

# Trạng thái CLS cuối luồng. Bảng CĐHA "đang xử lý" loại đúng trạng thái này ra.
TRANG_THAI_TRA_KQ = "Trả kết quả"

# `dim_trang_thai_cls.loai` — bộ trạng thái của XN và CĐHA khác nhau, luôn lọc kèm.
LOAI_CDHA = "CĐHA"


class BaseClsRepository:
    def __init__(self, db: Database, sources: ClsSources):
        self.db = db
        self.gold = sources.gold
        self.silver = sources.silver

    def _q(self, sql: str, fallback: Any):
        """Chạy SQL, nuốt lỗi → `fallback`.

        QUY ƯỚC QUAN TRỌNG dùng khắp module: gọi với `fallback=None` để PHÂN BIỆT
        được hai chuyện mà HTTP 200 không nói ra:
            None  → không đọc được (Trino tắt / bảng chưa tạo / SQL sai)
            []    → đọc được, nhưng không có dòng nào
        Service dựa vào đó để hiện "chưa đọc được kho dữ liệu" thay vì bịa số 0.
        """
        return self.db.query_or(sql, fallback)

    # ── Tên bảng ─────────────────────────────────────────────────────────────
    def t(self, name: str) -> str:
        """Tên bảng silver đủ catalog.schema (đọc từ HDOS_SILVER_SCHEMA)."""
        return self.silver.table(name)

    def ts(self, col: str) -> str:
        """Biểu thức timestamp của một cột thời gian silver.

        Đi qua Source.ts() chứ không dùng thẳng tên cột: nếu nguồn được trỏ sang
        mart varchar (HDOS_SILVER_TIME_VARCHAR=1) thì cột time_* là chuỗi ISO và
        phải from_iso8601_timestamp trước khi date()/date_diff().
        """
        return self.silver.ts(col)

    # ── Ngày báo cáo ─────────────────────────────────────────────────────────
    #
    # NEO THEO `t_chi_dinh`, KHÔNG theo `t_tra_kq` — đây là chỗ đã vấp một lần,
    # đừng đổi lại:
    #
    # Neo bằng `max(date(t_tra_kq))` nghe hợp lý ("ngày mới nhất có kết quả") nhưng
    # SAI trên dữ liệu thật. Nuôi cấy vi sinh mất 24–72h nên kết quả của nó rơi sang
    # ngày HÔM SAU mọi loại khác. Ngày lớn nhất theo mốc trả kết quả vì thế là cái
    # ĐUÔI THƯA chỉ còn vài ca chậm: TAT Huyết học/Sinh hóa biến mất khỏi card lẫn
    # biểu đồ, bảng Critical Values rỗng — mà tất cả đều trả HTTP 200 nên không có
    # dấu hiệu gì là đang sai. (Đã tái hiện đúng như vậy trên .60 ngày 27/07/2026.)
    #
    # `t_chi_dinh` là ngày VẬN HÀNH: mọi ca đều có mốc này và nó dày đều, nên nó
    # định nghĩa "hôm nay" cho cả module. Các widget vẫn lọc theo đúng cột ngữ nghĩa
    # của mình (TAT và Critical Values lọc `date(t_tra_kq) = <ngày neo>` như spec),
    # chỉ có GIÁ TRỊ ngày là chung — nhờ vậy mọi widget nói về cùng một ngày.

    def _ngay_neo(self, table: str) -> str:
        """SQL CON: ngày báo cáo của một bảng fact = ngày chỉ định mới nhất."""
        return f"(SELECT max(date({self.ts('t_chi_dinh')})) FROM {self.t(table)})"

    def ngay_bao_cao(self, table: str) -> str | None:
        """Ngày báo cáo dạng ISO ('2026-07-27'). None nếu chưa đọc được / bảng rỗng."""
        rows = self._q(
            f"SELECT max(date({self.ts('t_chi_dinh')})) AS d FROM {self.t(table)}", None)
        return str(rows[0]["d"]) if rows and rows[0]["d"] else None

    # ── Truy vấn nền (nhiều nghiệp vụ dùng) ──────────────────────────────────
    def tat_theo_nhom_xn(self) -> list[dict] | None:
        """TAT thực tế vs tiêu chuẩn, theo từng nhóm XN, tại ngày báo cáo.

        Phục vụ CẢ HAI: 2 card TAT của /lab/kpis và biểu đồ /lab/tat — cùng một
        con số thì phải cùng một câu query, để card và biểu đồ không bao giờ lệch.

        TAT = t_lay_mau → t_tra_kq (spec: DATEDIFF(MI, t_lay_mau, t_tra_kq)). Mốc
        bắt đầu là LẤY MẪU chứ không phải chỉ định: thời gian bệnh nhân đi từ phòng
        khám xuống phòng lấy máu không phải lỗi của phòng xét nghiệm.

        CỐ Ý KHÔNG dùng `fact_ket_qua_xn.tat_phut` (cột bên gửi tính sẵn): ở đây cần
        trung bình theo nhóm tại một ngày, tính thẳng từ 2 mốc thì không phụ thuộc
        việc bên gửi có điền cột đó hay không. Nên đối chiếu định kỳ hai bên.

        Spec còn JOIN `dim_muc_uu_tien` để tách STAT/thường — KHÔNG CÓ bảng đó trong
        12 dim đã chốt, nên chiều ưu tiên bị bỏ. Thêm được bảng thì thêm cột vào đây.
        """
        return self._q(
            f"SELECT n.ten_nhom_xn AS nhom, "
            f"       CAST(round(avg(date_diff('minute', {self.ts('f.t_lay_mau')}, "
            f"                                {self.ts('f.t_tra_kq')}))) AS integer) AS tat_thuc_te_phut, "
            f"       CAST(max(n.tat_tieu_chuan_phut) AS integer) AS tat_tieu_chuan_phut, "
            f"       CAST(count(*) AS integer) AS so_ca "
            f"FROM {self.t('fact_ket_qua_xn')} f "
            # ⚠️ f.ma_xn ↔ x.ma_dv_xn — lệch tên, xem bẫy #1 đầu file.
            f"JOIN {self.t('dim_xet_nghiem')} x ON x.ma_dv_xn = f.ma_xn "
            f"JOIN {self.t('dim_nhom_xn')} n ON n.ma_nhom_xn = x.ma_nhom_xn "
            f"WHERE f.t_tra_kq IS NOT NULL AND f.t_lay_mau IS NOT NULL "
            # Kết quả TRẢ trong ngày báo cáo (đúng ngữ nghĩa spec), nhưng ngày báo
            # cáo neo theo t_chi_dinh — xem cảnh báo ở `_ngay_neo`.
            f"  AND date({self.ts('f.t_tra_kq')}) = {self._ngay_neo('fact_ket_qua_xn')} "
            f"GROUP BY n.ten_nhom_xn "
            f"ORDER BY n.ten_nhom_xn", None)

    # ── Fragment cho GOLD (hiện KHÔNG có caller — xem đầu file) ──────────────
    def _latest(self, table: str, cols: str) -> dict | None:
        """Dòng mart của ngày mới nhất. None khi chưa đọc được."""
        rows = self._q(
            f"SELECT {cols} FROM {self.gold.table(table)} "
            f"ORDER BY date_key DESC LIMIT 1", None)
        return rows[0] if rows else None

    def _daily(self, table: str, cols: str, limit: int) -> list[dict]:
        """Chuỗi ngày gần nhất để vẽ biểu đồ. Fallback [] — endpoint này không có
        mock, chưa đọc được thì trả mảng rỗng chứ không bịa số."""
        return self._q(
            f"SELECT {cols} FROM {self.gold.table(table)} "
            f"ORDER BY date_key DESC LIMIT {limit}", [])
