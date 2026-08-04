"""Truy vấn /care-status — đếm lượt khám của HÔM NAY theo 7 trạng thái trong luồng.

MỘT CÂU, MỘT DÒNG, 7 CỘT (conditional aggregation) thay vì 7 CTE UNION ALL như
`m01/features/status_breakdown`: ở đó danh sách trạng thái do DIM quyết định nên
phải LEFT JOIN từ dim để trạng thái rỗng vẫn ra dòng; ở đây 7 trạng thái là danh
sách CỐ ĐỊNH do spec định nghĩa (`common/care_status.py` giữ nó), nên không có
chuyện "thiếu dòng" và một lượt truy vấn là đủ.

Ba dim đều LEFT JOIN, không INNER: một lượt khám có `trang_thai_xn_id` lạ (dim chưa
khai) vẫn phải được tính vào "Đăng ký khám". INNER JOIN sẽ lặng lẽ bỏ nó và tổng
đăng ký hụt so với M01 mà không ai biết vì sao.

count(DISTINCT so_kham_benh_id) — spec ghi rõ "không trùng lặp" ở cả 7 chỉ số.

Các trạng thái KHÔNG BẢO ĐẢM loại trừ nhau: spec mô tả 7 CHỖ bệnh nhân có thể đang
đứng, không phải một phễu 7 bậc. Đừng "sửa" bằng cách thêm điều kiện loại trừ giữa
các ô — chồng lấn thật (một lượt vừa có KQ vừa đã xuất thuốc mà chưa đóng) là hợp
lệ và phải giữ.

NHƯNG CHỒNG LẤN HỢP LỆ KHÁC VỚI ĐẾM NHẦM, và bản trước lẫn hai thứ đó (sửa
04/08/2026). Đo trên .60 ngày 04/08/2026, 7 ô cộng ra 74 trên tổng 50 lượt đăng ký.
Bổ ra từng lượt thì thấy hai lỗi VIẾT HỤT ĐIỀU KIỆN, không phải chồng lấn theo
thiết kế — chi tiết ở chú thích 4 và 5 dưới `DIEU_KIEN`:

    26 lượt   đã đóng sổ, đã thanh toán   vẫn bị đếm ở "Nhận KQ"     → đếm 2 lần
     2 lượt   đang lấy mẫu / đang chạy máy  không lọt ô nào           → mất tích

Vá xong, cùng ngày đó: 6 · 6 · 3 · 0 · 0 · 35 — cộng đúng 50. Bảy ô vốn LÀ một phân
hoạch trên bộ dữ liệu này; chỉ hai câu điều kiện làm nó trông như không phải.

⚠️ "Kê đơn" LUÔN RA 0 TRÊN DỮ LIỆU SEED, và đó KHÔNG phải lỗi SQL: trong
`seed/fact_kham_chua_benh.csv`, mọi lượt 'Đã xuất thuốc' đều đã có
`time_hoan_thanh` — dữ liệu mẫu coi xuất thuốc và đóng lượt là cùng một thời điểm,
nên không có lượt nào "đã kê đơn mà chưa đóng". Ô này chỉ có số khi dữ liệu thật có
lượt kê đơn xong nhưng chưa hoàn thành.
"""

from ...common.repository import BaseExecutiveRepository

# Điều kiện SQL của từng trạng thái, khớp `TRANG_THAI` trong common/care_status.py.
# Alias ở đây LÀ khoá `ma` bên đó — thêm trạng thái thì phải thêm ở CẢ HAI chỗ.
#
# ── BA CHỖ SPEC TỰ MÂU THUẪN VỚI DỮ LIỆU THẬT, và cách xử lý ────────────────────
#
# 1. "Đang khám": spec viết `time_chi_dinh_cls IS NULL time_chi_dinh_cls IS NOT NULL`
#    — hai điều kiện ngược nhau, dính liền, thiếu toán tử. Lấy theo cột "Ý nghĩa"
#    của chính spec: "Bác sĩ đang khám lâm sàng lần 1 (CHƯA chỉ định đi xét nghiệm)"
#    → dùng IS NULL. Chọn IS NOT NULL sẽ trùng ý nghĩa với "Chờ CLS" ngay dòng dưới.
#
# 2. "Kê đơn": spec viết `trang_thai_ylenh_thuoc = 'Yes'`. Cột này KHÔNG phải
#    boolean — giá trị thật trong fact là 'Đã xuất thuốc' / 'Chưa có y lệnh'. 'Yes'
#    nghĩa là "có y lệnh thuốc", tức 'Đã xuất thuốc'. So với 'Yes' thì ô này luôn 0.
#
# 3. "Nhận KQ": spec viết cột `time_ra_y_lenh`; tên thật là `time_ra_ylenh` (không
#    có gạch dưới giữa y và lenh). Sai tên cột thì Trino ném lỗi và `query_or` nuốt
#    lỗi → cả widget rỗng âm thầm.
DIEU_KIEN = {
    "cho_kham": "dk.trang_thai_kham_desc = 'Đang chờ'",
    "dang_kham": ("dk.trang_thai_kham_desc = 'Đang khám' "
                  "AND f.time_chi_dinh_cls IS NULL"),
    # 4. "Chờ CLS": spec chỉ nêu 'Chờ xét nghiệm', nhưng cột "Ý nghĩa" của CHÍNH nó
    #    viết "đang đi LẤY MẪU hoặc đang ĐỢI MÁY CHẠY" — tức đúng hai trạng thái
    #    'Đã lấy mẫu' và 'Đang xét nghiệm' nữa (dim có 6 giá trị, xem
    #    `dim_trang_thai_xn`). Bắt mỗi 'Chờ xét nghiệm' thì bệnh nhân vừa bị chọc
    #    ven xong BIẾN MẤT khỏi widget: không ô nào chứa họ, và tổng 7 ô hụt so với
    #    số đăng ký. Đo trên .60 ngày 04/08/2026: SK20260804-0017 ('Đã lấy mẫu') và
    #    -0018 ('Đang xét nghiệm') rơi ra ngoài cả 7 ô.
    "cho_cls": ("dx.trang_thai_xn_desc IN "
                "('Chờ xét nghiệm', 'Đã lấy mẫu', 'Đang xét nghiệm') "
                "AND f.time_chi_dinh_cls IS NOT NULL"),
    # 5. "Nhận KQ" PHẢI LOẠI LƯỢT ĐÃ ĐÓNG (`time_hoan_thanh IS NULL`).
    #
    #    Ô này nghĩa là "bệnh nhân ĐANG quay lại phòng khám đợi bác sĩ đọc kết
    #    luận" — một người còn đứng trong viện. Thiếu chốt đó thì `time_ra_ylenh
    #    IS NULL` bị đọc sai nghĩa: với lượt ĐÃ ĐÓNG nó không có nghĩa "bác sĩ chưa
    #    đọc" mà là "lượt này không phát sinh y lệnh thuốc nào".
    #
    #    Đo trên .60 ngày 04/08/2026: 26/50 lượt lọt ô này đều đã có
    #    `time_hoan_thanh`, đã khám xong, đã thanh toán, và 0/26 có y lệnh thuốc —
    #    26 người đã về nhà vẫn bị đếm là đang ngồi đợi. Chính 26 lượt đó làm 7 ô
    #    cộng ra 74 trên tổng 50 đăng ký và người xem tưởng widget hỏng.
    #
    #    Ô "Kê đơn" ngay dưới đã có đúng chốt này từ đầu; ở đây là viết hụt.
    "nhan_kq": ("dx.trang_thai_xn_desc = 'Đã trả kết quả' "
                "AND f.time_ra_ylenh IS NULL "
                "AND f.time_hoan_thanh IS NULL"),
    "ke_don": ("f.trang_thai_ylenh_thuoc = 'Đã xuất thuốc' "
               "AND f.time_hoan_thanh IS NULL"),
    "hoan_thanh": ("dk.trang_thai_kham_desc = 'Đã khám xong' "
                   "AND dtt.ma_thanh_toan_decs = 'Đã thanh toán'"),
}


class CareStatusRepository(BaseExecutiveRepository):
    def care_status(self, ngay: str | None = None) -> dict | None:
        """Số lượt khám ở từng trạng thái. `ngay` None ⇒ hôm nay (current_date).

        Trả None khi Trino chưa trả lời → service giữ số mock.
        """
        src = self.silver
        moc = f"DATE '{ngay}'" if ngay else "current_date"

        # "Đăng ký khám" = TỔNG lượt của ngày: mọi lượt đều đã qua bước đăng ký,
        # nên nó không có điều kiện riêng.
        cot = ["count(DISTINCT f.so_kham_benh_id) AS dang_ky"] + [
            f"count(DISTINCT CASE WHEN {dk} THEN f.so_kham_benh_id END) AS {ma}"
            for ma, dk in DIEU_KIEN.items()
        ]

        rows = self._q(
            f"SELECT {', '.join(cot)} "
            f"FROM {src.table('fact_kham_chua_benh')} f "
            f"LEFT JOIN {src.table('dim_trang_thai_kham')} dk "
            f"       ON dk.trang_thai_kham_id = f.trang_thai_kham_id "
            f"LEFT JOIN {src.table('dim_trang_thai_xn')} dx "
            f"       ON dx.trang_thai_xn_id = f.trang_thai_xn_id "
            f"LEFT JOIN {src.table('dim_tt_thanh_toan')} dtt "
            f"       ON dtt.ma_tt_thanh_toan = f.ma_tt_thanh_toan "
            f"WHERE {self._ngay('f.time_dang_ky_kham')} = {moc}", None)
        return rows[0] if rows else None
