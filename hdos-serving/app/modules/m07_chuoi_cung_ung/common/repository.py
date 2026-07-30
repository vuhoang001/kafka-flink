"""Base repository dùng chung cho mọi nghiệp vụ m07 (kho thuốc & VTYT).

Giữ `db` (nguồn thực thi), 2 nguồn dữ liệu, và các FRAGMENT SQL lặp lại.
Repository của từng nghiệp vụ kế thừa class này rồi chỉ thêm câu query riêng.

HAI NGUỒN, ĐỪNG LẪN:
  * `silver` — luồng ingest của ta (`fact_ton_kho_snapshot` + 4 dim kho). Nguồn
    của toàn bộ phần tồn kho.
  * `gold` — mart dược của partner. Chỉ 3 endpoint kế thừa dùng, và KHÔNG join
    được với silver (khoá mặt hàng lệch — xem `ChuoiCungUngSources`).

NĂM CÁI BẪY CỦA DỮ LIỆU TỒN KHO — đừng lặp lại:

1. TỒN CỦA MỘT MÃ LÀ TỔNG NHIỀU DÒNG. Grain của fact là (ngày × kho × mã × lô).
   Viết `WHERE sl_ton_kho <= 0` để tìm hàng hết kho là SAI: mặt hàng còn 900 viên
   ở lô B vẫn bị đếm hết chỉ vì lô A đã cạn. Phải `GROUP BY ma_thuoc_vtyt` rồi mới
   so ngưỡng — đó là lý do mọi câu ở đây đi qua CTE `ton` bên dưới.

2. NEO THEO NGÀY CHỐT MỚI NHẤT, không `current_date`. Cùng lý do đã ghi ở
   `m03/common/repository.py` và `m04/common/repository.py`: luồng ingest nạp theo
   lô, lọc cứng `current_date` thì cả màn hình ra 0 mà không ai biết là "kho trống"
   hay "chưa nạp dữ liệu". Bỏ điều kiện ngày đi cũng sai — bảng có 7 ngày chốt,
   quét cả bảng thì tồn cộng gấp 7 lần.

3. DANH SÁCH ĐI TỪ DIM, KHÔNG TỪ FACT. Mặt hàng hết sạch có thể KHÔNG còn dòng
   nào trong snapshot — đi từ fact thì đúng những mã cần cảnh báo lại biến mất
   khỏi màn hình. `LEFT JOIN` từ `dim_thuoc_vtyt` + `coalesce(ton, 0)`. Đây cũng
   là điều kiện để 3 chip lọc cộng lại đúng bằng tổng danh mục.

4. HẠN DÙNG GẮN VỚI LÔ, KHÔNG GẮN VỚI MÃ. "Hạn dùng của một mặt hàng" = hạn SỚM
   NHẤT trong các lô CÒN TỒN (FEFO). Bỏ điều kiện `sl_ton_kho > 0` thì màn hình
   giục xuất gấp một lô đã hết từ lâu.

5. `sl_ton_min` CÓ THỂ NULL (mặt hàng chưa đặt định mức). `ton < NULL` trong SQL
   ra NULL chứ không ra false, nên nhánh CASE phải kiểm `IS NOT NULL` trước —
   thiếu là mặt hàng chưa đặt định mức rơi khỏi mọi nhánh và thành 'OK' một cách
   tình cờ chứ không phải do quy tắc.

VÌ SAO KHÔNG DÙNG `co_dau_thau` / `don_gia_thau` Ở ĐÂU: bốn cột đấu thầu có trong
danh mục nhưng KHÔNG KPI nào của spec đọc tới. Khai ở tầng ingest để không mất dữ
liệu, nhưng đừng tưởng màn hình đang hiển thị chúng — muốn dựng "giá trị tồn kho"
thì đó là nghiệp vụ mới, không phải sửa câu có sẵn.
"""

from typing import Any

from app.core.database import Database
from app.core.sources import ChuoiCungUngSources

# Ba trạng thái tồn — CÙNG một định nghĩa cho card, cho chip lọc và cho cột
# "Trạng thái" của bảng. Cố ý gom vào một hằng: card báo "9 mã sắp hết" mà bảng
# lọc ra 11 dòng thì cả hai đều mất tin cậy (đúng bài học của
# `or_kpis.trang_thai_phong` bên m04).
#
# `t.ton` đã là tổng theo mã (bẫy #1), `sl_ton_min` kiểm NULL trước (bẫy #5).
TRANG_THAI_SQL = (
    "CASE WHEN coalesce(t.ton, 0) <= 0 THEN 'OUT' "
    "     WHEN d.sl_ton_min IS NOT NULL AND t.ton < d.sl_ton_min THEN 'LOW' "
    "     ELSE 'OK' END"
)

TRANG_THAI_HOP_LE = ("OUT", "LOW", "OK")

# Cửa sổ cảnh báo cận date theo spec (ngày).
NGUONG_CAN_DATE = 30

# `ngay_key` là SỐ 20260727, không phải date — mọi phép trừ ngày phải đổi kiểu
# trước. `date_diff('day', 20260727, han_su_dung)` không chạy, mà `han - ngay_key`
# thì càng sai (hiệu hai số nguyên, tháng 12→01 nhảy 8870).
NGAY_CHOT_DATE = "CAST(date_parse(CAST(chot.k AS varchar), '%Y%m%d') AS date)"


class BaseKhoRepository:
    def __init__(self, db: Database, sources: ChuoiCungUngSources):
        self.db = db
        self.gold = sources.gold
        self.silver = sources.silver

    def _q(self, sql: str, fallback: Any):
        """Chạy SQL, nuốt lỗi → `fallback`.

        QUY ƯỚC QUAN TRỌNG dùng khắp module (giống hệt m03/m04): gọi với
        `fallback=None` để PHÂN BIỆT hai chuyện mà HTTP 200 không nói ra:
            None  → không đọc được (Trino tắt / bảng chưa tạo / SQL sai)
            []    → đọc được, nhưng không có dòng nào
        Service dựa vào đó để hiện "chưa đọc được kho dữ liệu" thay vì bịa số 0.
        """
        return self.db.query_or(sql, fallback)

    def t(self, name: str) -> str:
        """Tên bảng silver đủ catalog.schema (đọc từ HDOS_SILVER_SCHEMA)."""
        return self.silver.table(name)

    # ── Ngày chốt kho ────────────────────────────────────────────────────────
    def ngay_chot(self) -> int | None:
        """Ngày chốt mới nhất dạng YYYYMMDD (20260727). None nếu chưa đọc được."""
        rows = self._q(
            f"SELECT max(ngay_key) AS k FROM {self.t('fact_ton_kho_snapshot')}", None)
        return rows[0]["k"] if rows and rows[0]["k"] else None

    # ── Khối CTE dùng lại ở mọi nghiệp vụ ────────────────────────────────────
    def _cte_ton(self) -> str:
        """CTE `chot` + `ton`: tồn GỘP THEO MÃ tại ngày chốt mới nhất.

        `han_gan_nhat` chỉ xét lô CÒN TỒN (bẫy #4). `so_lo_con_ton` đi kèm để
        drawer chi tiết và card cận date không phải đếm lại bằng câu khác.
        """
        fact = self.t("fact_ton_kho_snapshot")
        return (
            f"chot AS (SELECT max(ngay_key) AS k FROM {fact}), "
            f"ton AS ("
            f"  SELECT f.ma_thuoc_vtyt, "
            f"         sum(f.sl_ton_kho) AS ton, "
            f"         min(CASE WHEN f.sl_ton_kho > 0 THEN f.han_su_dung END) AS han_gan_nhat, "
            f"         CAST(count_if(f.sl_ton_kho > 0) AS integer) AS so_lo_con_ton "
            f"  FROM {fact} f CROSS JOIN chot "
            f"  WHERE f.ngay_key = chot.k "
            f"  GROUP BY f.ma_thuoc_vtyt"
            f")"
        )

    def _tu_danh_muc(self) -> str:
        """FROM/JOIN chuẩn: đi TỪ DANH MỤC, LEFT JOIN sang tồn (bẫy #3).

        `CROSS JOIN chot` để câu ngoài dùng được `NGAY_CHOT_DATE` (tính số ngày
        còn hạn). `chot` luôn đúng MỘT dòng (`max()` không GROUP BY) nên cross
        join không nhân bản gì — bảng rỗng thì dòng đó mang NULL, và service bắt
        trường hợp đó qua `ngay_chot() is None`.
        """
        return (f"FROM {self.t('dim_thuoc_vtyt')} d "
                f"CROSS JOIN chot "
                f"LEFT JOIN ton t ON t.ma_thuoc_vtyt = d.ma_thuoc_vtyt ")

    # ── Cột dùng chung cho bảng danh sách & drawer chi tiết ──────────────────
    #
    # ⚠️ SQL viết `d.ma_nhom_abc` CHỮ THƯỜNG, trong khi cột khai ở
    # `silver.TABLE_SPECS` là `ma_nhom_ABC` (giữ đúng cách viết của spec, y như
    # `is_phan_cong_KCB` bên M01). Đã kiểm trên Trino .60: `SHOW COLUMNS` trả về
    # tên đã hạ chữ thường, và `SELECT count_if(is_phan_cong_kcb)` chạy bình
    # thường. Nghĩa là viết thường thì ĐÚNG; thứ làm hỏng câu là bọc nháy kép
    # (`"ma_nhom_ABC"`) — lúc đó Trino tìm đúng tên có hoa và không thấy.
    COT_MAT_HANG = (
        "d.ma_thuoc_vtyt, "
        "d.ten_thuoc_vtyt, "
        "d.don_vi_tinh, "
        "d.ma_nhom_abc, "
        "d.ma_nhom_ven, "
        "d.sl_ton_min, "
        "coalesce(t.ton, 0) AS ton, "
        "t.han_gan_nhat, "
        "coalesce(t.so_lo_con_ton, 0) AS so_lo_con_ton, "
        f"date_diff('day', {NGAY_CHOT_DATE}, t.han_gan_nhat) AS so_ngay_con_han, "
        f"{TRANG_THAI_SQL} AS trang_thai"
    )
