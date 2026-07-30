"""Base repository dùng chung cho mọi nghiệp vụ m04.

Giữ `db` (nguồn thực thi), 2 nguồn dữ liệu, và các FRAGMENT SQL lặp lại.
Repository của từng nghiệp vụ kế thừa class này rồi chỉ thêm câu query riêng.

HAI NGUỒN, ĐỪNG LẪN:
  * `silver` — luồng ingest của ta (`fact_phau_thuat`, `fact_vat_tu_phau_thuat`
    + các dim M04). Nguồn của gần như toàn bộ m04.
  * `gold` — `mart_surgery_stats` của partner, tổng hợp theo khoa. Chỉ
    /stats-by-department dùng.

NĂM CÁI BẪY CỦA DỮ LIỆU PHẪU THUẬT — đừng lặp lại:

1. `fact_phau_thuat.ma_dich_vu` trỏ `dim_dich_vu.ma_dv_phau_thuat` — HAI TÊN KHÁC
   NHAU cho cùng một khoá (đúng kiểu lệch `ma_xn` ↔ `ma_dv_xn` bên m03). Viết
   `ON d.ma_dich_vu = f.ma_dich_vu` là join vào cột không tồn tại.
   May là fact đã chép sẵn `ten_dich_vu`, nên phần lớn widget KHÔNG cần join dim
   này — chỉ cần khi lấy `time_tieu_chuan_phau_thuat` mới nhất của danh mục.

2. TAI BIẾN & TỬ VONG dùng mã `0 = "Không"` ⇒ MỌI ca đều có giá trị. Đếm `<> 0`,
   KHÔNG phải `IS NOT NULL` — viết IS NOT NULL là ra 100% ca tai biến. Đây là
   khác biệt lớn nhất so với các fact khác, và nó không có dấu hiệu gì khi sai.

3. `fact_vat_tu_phau_thuat` KHÔNG có cột ngày. Lọc theo ngày phải join
   `ca_phau_thuat_id` sang `fact_phau_thuat`. Cố ý bỏ cột ngày ở bảng con: khoá
   ngày của fact cha được suy lại từ `time_bat_dau_phau_thuat` sau khi seed tịnh
   tiến thời gian, ca mổ vắt qua nửa đêm là hai bên lệch nhau một ngày.

4. CA ĐANG MỔ nhận diện bằng `time_ket_thuc_phau_thuat IS NULL`, KHÔNG bằng
   `ma_trang_thai_phong_mo = 3`. Mã trạng thái là ẢNH CHỤP lúc ghi ca, còn ca chưa
   đóng là sự thật hiện tại — hai thứ lệch nhau khi điều dưỡng quên bấm kết thúc.

5. `time_tieu_chuan_phau_thuat` trên fact là NGƯỠNG cam kết (phút), không phải số
   đo. Thời gian thực tế = ket_thuc − bat_dau. So hai thứ mới ra "ca kéo dài quá
   mức"; đừng cộng chúng vào nhau.

NGÀY BÁO CÁO — vì sao không dùng thẳng `current_date`: y hệt lý do đã ghi ở
`m03/common/repository.py`. Luồng ingest nạp theo lô, lọc cứng `current_date` thì
cả màn hình ra 0 mà không ai biết là "chưa có ca mổ" hay "chưa nạp dữ liệu". Nên
neo theo NGÀY MỚI NHẤT CÓ DỮ LIỆU và service gắn mốc ngày vào nhãn.

Neo theo `time_bat_dau_phau_thuat`, KHÔNG theo `ngay_key`: hai cột này khớp nhau
trong dữ liệu sạch, nhưng mốc bắt đầu là thứ luôn có và luôn đúng, còn `ngay_key`
là khoá dẫn xuất — bên gửi tính sai một lần là cả module neo lệch.
"""

from typing import Any

from app.core.database import Database
from app.core.sources import PhauThuatSources

# Mã trạng thái phòng mổ (dim_trang_thai_phong_mo). Danh mục ĐÓNG 3 mã.
TT_VE_SINH, TT_SAN_SANG, TT_DANG_MO = 1, 2, 3

# Nhãn dùng khi phòng không có ca nào trong ngày báo cáo: không có ca thì không có
# dòng fact nào để đọc trạng thái, mà phòng vẫn phải hiện trên màn hình.
TT_MAC_DINH = "Sẵn sàng"


class BasePhauThuatRepository:
    def __init__(self, db: Database, sources: PhauThuatSources):
        self.db = db
        self.gold = sources.gold
        self.silver = sources.silver

    def _q(self, sql: str, fallback: Any):
        """Chạy SQL, nuốt lỗi → `fallback`.

        QUY ƯỚC QUAN TRỌNG dùng khắp module (giống hệt m03): gọi với
        `fallback=None` để PHÂN BIỆT hai chuyện mà HTTP 200 không nói ra:
            None  → không đọc được (Trino tắt / bảng chưa tạo / SQL sai)
            []    → đọc được, nhưng không có dòng nào
        Service dựa vào đó để hiện "chưa đọc được kho dữ liệu" thay vì bịa số 0.
        """
        return self.db.query_or(sql, fallback)

    # ── BẢNG PHẲNG: gộp về cấp ca trước khi đếm ─────────────────────────────
    #
    # ⚠️ TỪ 28/07/2026 `fact_phau_thuat` CÓ HẠT = 1 VẬT TƯ × 1 CA (theo yêu cầu
    # chủ dự án: mọi thứ ghim vào một bản ghi, không tách bảng con). Nghĩa là
    # `ca_phau_thuat_id` KHÔNG CÒN DUY NHẤT — một ca dùng 6 loại vật tư thì có 6
    # dòng, 22 cột cấp ca lặp lại y hệt.
    #
    # Hệ quả nếu đọc thẳng bảng gốc:
    #   · `count(*)`            → 281 thay vì 46 ca
    #   · `avg(thời gian mổ)`   → lệch, vì ca nhiều vật tư bị cân nặng hơn
    #   · `count_if(tai_bien<>0)` → đếm thừa gấp số vật tư của ca đó
    #
    # Nên MỌI truy vấn cấp CA phải đi qua `bang_ca()` thay vì `t('fact_phau_thuat')`.
    # Chỉ truy vấn về VẬT TƯ mới đọc bảng gốc.
    #
    # Dùng `DISTINCT` chứ không `GROUP BY … row_number()`: 22 cột cấp ca giống hệt
    # nhau trên mọi dòng của cùng một ca (bộ sinh chép nguyên), nên DISTINCT là đủ
    # và rẻ hơn. Nếu về sau bên gửi để chúng lệch nhau giữa các dòng thì DISTINCT
    # sẽ nhân dòng trở lại — lúc đó phải đổi sang lấy dòng đầu theo row_number,
    # và đó cũng là dấu hiệu dữ liệu nguồn đang mâu thuẫn.
    _COT_CAP_CA = (
        "ca_phau_thuat_id, benh_nhan_ma, benh_nhan_ten, ma_phong_ban, ma_phong_mo, "
        "ma_dich_vu, ten_dich_vu, phuong_phap_pttt, phuong_phap_vo_cam, "
        "time_bat_dau_phau_thuat, time_ket_thuc_phau_thuat, time_tieu_chuan_phau_thuat, "
        "ma_trang_thai_phong_mo, bac_si_pt, phu_mo_1, phu_mo_2, bac_si_gay_me, "
        "phu_me_1, phu_me_2, dieu_duong, ma_tt_tai_bien, ma_tinh_trang_tv, ngay_key"
    )

    def bang_ca(self) -> str:
        """Sub-query CẤP CA (đã khử trùng lặp do vật tư nhân dòng).

        TÊN LÀ `bang_ca`, KHÔNG PHẢI `ca_mo`: `SurgeryCasesRepository` đã có sẵn
        một method tên `ca_mo(loai, limit, …)` trả danh sách ca. Đặt trùng tên thì
        lớp con CHE method của lớp cha, và lời gọi `self.ca_mo()` trong SQL rơi vào
        method kia — đã vấp: /surgeries trả 500 "missing 2 required positional
        arguments". Kế thừa mà đặt trùng tên là lỗi im lặng ở mọi lớp con khác.

        Dùng thay cho `self.t('fact_phau_thuat')` ở mọi truy vấn đếm/thống kê ca.
        """
        return f"(SELECT DISTINCT {self._COT_CAP_CA} FROM {self.t('fact_phau_thuat')})"

    # ── Tên bảng & biểu thức thời gian ───────────────────────────────────────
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

    def bay_gio(self) -> str:
        """Biểu thức "bây giờ" CÙNG KIỂU với cột thời gian của nguồn.

        Trino đòi hai vế của date_diff cùng kiểu, và hai nguồn cho ra hai kiểu khác
        nhau: cột timestamp thật (iceberg) là timestamp KHÔNG zone → phải so với
        `localtimestamp`; còn nguồn varchar đi qua from_iso8601_timestamp lại ra
        timestamp CÓ zone → phải so với `current_timestamp`. Trộn nhầm là lỗi kiểu,
        cả câu hỏng chứ không phải lệch số.

        Cả hai đều tính theo múi giờ SESSION, mà session luôn đặt Asia/Ho_Chi_Minh
        (TRINO_TIMEZONE trong app/shared/trino_client.py) — nên khớp với giờ địa
        phương lưu trong cột time_*.
        """
        return "current_timestamp" if self.silver.time_is_varchar else "localtimestamp"

    # ── Ngày báo cáo ─────────────────────────────────────────────────────────
    def _ngay_neo(self) -> str:
        """SQL CON: ngày báo cáo = HÔM NAY.

        Trước 29/07/2026 là `max(date(time_bat_dau_phau_thuat))` — ngày có ca mổ
        mới nhất. Đổi cùng lúc với M01/M03 để cả ba module nói về cùng một ngày;
        lý do đầy đủ ghi ở `m03_can_lam_sang/common/repository.py`.
        """
        return "current_date"

    def ngay_bao_cao(self) -> str | None:
        """Ngày báo cáo dạng ISO ('2026-07-29') = hôm nay. None nếu Trino không đọc được.

        Hỏi Trino chứ không dùng `date.today()` của Python — ngày phải là ngày mà
        QUERY nhìn thấy (timezone session Asia/Ho_Chi_Minh), xem `bay_gio()`.
        """
        rows = self._q("SELECT current_date AS d", None)
        return str(rows[0]["d"]) if rows and rows[0]["d"] else None

    def _trong_ngay_bao_cao(self, alias: str = "f") -> str:
        """Fragment WHERE: ca mổ BẮT ĐẦU trong ngày báo cáo."""
        return (f"date({self.ts(f'{alias}.time_bat_dau_phau_thuat')}) = {self._ngay_neo()}")

    # ── Fragment kíp mổ (nhiều nghiệp vụ dùng) ───────────────────────────────
    #
    # Spec yêu cầu hiển thị ĐÚNG 3 vai trò trong mọi bảng ca mổ: Bác sĩ chính · Bác
    # sĩ gây mê · Điều dưỡng. Fact có 7 cột nhân sự (thêm 2 phụ mổ, 2 phụ mê) — cố
    # ý KHÔNG trả hết: bảng trên màn hình chỉ có chừng đó cột, và 4 join thừa nhân
    # lên mỗi query của module.
    #
    # LEFT JOIN, không JOIN: ca chưa phân công (cột NULL) vẫn phải hiện trong danh
    # sách — đó chính là ca cần nhìn.
    def _join_ekip(self, alias: str = "f") -> str:
        return (f"LEFT JOIN {self.t('dim_nhan_vien')} bs ON bs.ma_nhan_vien = {alias}.bac_si_pt "
                f"LEFT JOIN {self.t('dim_nhan_vien')} gm ON gm.ma_nhan_vien = {alias}.bac_si_gay_me "
                f"LEFT JOIN {self.t('dim_nhan_vien')} dd ON dd.ma_nhan_vien = {alias}.dieu_duong ")

    _COT_EKIP = ("bs.ten_nhan_vien AS bac_si_chinh, "
                 "gm.ten_nhan_vien AS bac_si_gay_me, "
                 "dd.ten_nhan_vien AS dieu_duong")
