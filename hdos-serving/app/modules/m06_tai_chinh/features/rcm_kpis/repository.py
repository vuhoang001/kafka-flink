"""Truy vấn /rcm/kpis — 3 card chu kỳ doanh thu (clean claim · denial · days in A/R)."""

from ...common.repository import TT_CHUA_GUI, TT_TU_CHOI, BaseTaiChinhRepository


class RcmKpisRepository(BaseTaiChinhRepository):
    """BA CHỈ SỐ, HAI MẪU SỐ KHÁC NHAU — đây là chỗ dễ sai nhất của tab này:

        clean claim rate → mẫu số là hồ sơ ĐÃ GỬI trong kỳ (đo chất lượng nhập liệu
                           NỘI BỘ, biết ngay khi gửi, không phải chờ BHXH)
        denial rate      → mẫu số là hồ sơ ĐÃ CÓ KẾT QUẢ (chỉ BHXH mới từ chối được)
        days in A/R      → cũng trên hồ sơ đã có kết quả, nhưng đo THỜI GIAN

    Lấy chung một mẫu số cho cả ba là sai theo hướng khó thấy: gộp hồ sơ đang chờ
    vào mẫu số của denial rate thì tỷ lệ từ chối tụt xuống mỗi khi nộp thêm hồ sơ
    mới — chỉ số "cải thiện" bằng cách nộp nhiều hơn.

    KỲ NEO CỦA CẢ BA LÀ THÁNG, và mỗi chỉ số neo theo MỐC CỦA CHÍNH NÓ: clean claim
    theo tháng GỬI hồ sơ, hai chỉ số kia theo tháng NHẬN KẾT QUẢ. Dùng chung một
    tháng thì tháng vừa nộp xong sẽ có clean claim rate mà chưa có denial rate, và
    hai card cạnh nhau nói về hai tập hồ sơ khác nhau mà không nhãn nào nói ra.
    """

    def clean_claim(self) -> list[dict] | None:
        """Tỷ lệ hồ sơ SẠCH NGAY LẦN GỬI ĐẦU, hai tháng gần nhất có hồ sơ gửi.

        ĐO BẰNG `lan_nop_dau`, không bằng trạng thái BHXH trả về: spec đặt chỉ số
        này ở nhóm "chất lượng nhập liệu đầu vào" và ghi rõ "realtime, trước khi
        gửi BHXH". Hồ sơ phải nộp lại lần hai là hồ sơ đã có lỗi — biết ngay lúc
        nộp lại, không cần chờ cơ quan bảo hiểm.

        (Câu SQL của spec trộn hai thứ: nó đếm `lan_nop_dau` nhưng lại lọc
        `trang_thai = CHẤP NHẬN`, tức chỉ tính trên hồ sơ đã được duyệt — như vậy
        thì "clean claim" không còn realtime nữa mà phụ thuộc tốc độ trả lời của
        BHXH. Lấy theo phần mô tả, không theo câu SQL.)
        """
        moc = self.ts("f.time_gui_ho_so")
        return self._q(
            f"SELECT format_datetime({moc}, 'yyyy-MM') AS thang, "
            f"       CAST(count(*) AS integer) AS tong, "
            f"       CAST(count_if(f.lan_nop_dau) AS integer) AS sach "
            f"FROM {self.t('fact_ra_soat_ho_so_bhyt')} f "
            f"WHERE f.time_gui_ho_so IS NOT NULL "
            f"GROUP BY format_datetime({moc}, 'yyyy-MM') "
            f"ORDER BY 1 DESC LIMIT 2", None)

    def denial_va_ar(self) -> list[dict] | None:
        """Denial rate + days in A/R, hai tháng gần nhất CÓ KẾT QUẢ — MỘT câu.

        Một câu chứ không hai vì cùng một tập hồ sơ và cùng một mốc neo: tách ra
        thì hai card có thể neo lệch tháng khi một tháng có kết quả nhưng không có
        hồ sơ bị từ chối, và không nhãn nào nói ra chuyện đó.

        `date_diff` tính TRONG SQL: hai mốc đều là timestamp của kho, đem về Python
        trừ nhau là trộn múi giờ của máy ứng dụng vào (xem `bay_gio()`).
        """
        moc = self.ts("f.time_bhxh_tra_ket_qua")
        gui = self.ts("f.time_gui_ho_so")
        return self._q(
            f"SELECT format_datetime({moc}, 'yyyy-MM') AS thang, "
            f"       CAST(count(*) AS integer) AS tong, "
            f"       CAST(count_if(f.trang_thai_hien_tai = '{TT_TU_CHOI}') AS integer) "
            f"            AS tu_choi, "
            f"       avg(date_diff('day', {gui}, {moc})) AS ngay_tb, "
            f"       CAST(max(date_diff('day', {gui}, {moc})) AS integer) AS ngay_max "
            f"FROM {self.t('fact_ra_soat_ho_so_bhyt')} f "
            f"WHERE f.time_bhxh_tra_ket_qua IS NOT NULL "
            f"  AND f.time_gui_ho_so IS NOT NULL "
            f"GROUP BY format_datetime({moc}, 'yyyy-MM') "
            f"ORDER BY 1 DESC LIMIT 2", None)

    def ton_dong(self) -> dict | None:
        """Hồ sơ ĐANG TỒN: chưa gửi và đã gửi mà chưa có kết quả.

        Không phải một card của spec, nhưng là mẫu số ngầm của cả ba card trên —
        trả kèm để nhãn nói được "22,1 ngày trên 31 hồ sơ đã có kết quả, còn 25 hồ
        sơ đang chờ". Thiếu con số đó thì một days-in-A/R rất đẹp có thể chỉ nghĩa
        là phần lớn hồ sơ còn chưa gửi đi.
        """
        rows = self._q(
            f"SELECT CAST(count_if(f.trang_thai_hien_tai = '{TT_CHUA_GUI}') AS integer) "
            f"            AS chua_gui, "
            f"       CAST(count_if(f.time_gui_ho_so IS NOT NULL "
            f"                     AND f.time_bhxh_tra_ket_qua IS NULL) AS integer) "
            f"            AS dang_cho, "
            f"       CAST(count(*) AS integer) AS tong "
            f"FROM {self.t('fact_ra_soat_ho_so_bhyt')} f", None)
        return rows[0] if rows else None
