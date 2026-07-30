"""Truy vấn /kpis — 4 card của tab Doanh thu realtime, mỗi card một mốc neo riêng."""

from ...common.repository import DOANH_THU_SQL, KQ_OK, TT_CHAP_NHAN, BaseTaiChinhRepository


class RevenueKpisRepository(BaseTaiChinhRepository):
    def doanh_thu_ngay_va_thang(self, ngay_key: int) -> dict | None:
        """Doanh thu NGÀY BÁO CÁO và LŨY KẾ THÁNG tới ngày đó — MỘT câu, hai cột.

        Một câu chứ không hai vì cùng một phép gộp trên cùng một bảng với cùng
        điều kiện `la_doanh_thu`: tách ra thì hai câu có đường để trôi khác nhau
        khi ai đó sửa điều kiện lọc ở một chỗ mà quên chỗ kia, và card "hôm nay"
        sẽ không còn là một lát cắt của card "tháng này".

        Lũy kế chặn trên bằng CHÍNH ngày báo cáo, không phải hết tháng: doanh thu
        "tháng hiện tại" phải là số ĐÃ THU tính tới hôm nay, còn cộng cả tháng thì
        với dữ liệu quá khứ nó lặng lẽ biến thành số của cả tháng đã đóng sổ.
        """
        thang = self.thang_cua(ngay_key)
        rows = self._q(
            f"SELECT sum(CASE WHEN f.date_key = {ngay_key} THEN f.thanh_tien END) AS ngay, "
            f"       sum(CASE WHEN f.date_key BETWEEN {thang * 100 + 1} AND {ngay_key} "
            f"                THEN f.thanh_tien END) AS thang, "
            f"       CAST(count_if(f.date_key = {ngay_key}) AS integer) AS so_dong_ngay "
            f"FROM {self.t('fact_thu_ngan')} f "
            f"WHERE {DOANH_THU_SQL}", None)
        return rows[0] if rows else None

    # `ngay_doi_soat_moi()` nằm ở BASE, dùng chung với `/billing-alerts`: card này
    # và bảng mà nó mở ra phải neo cùng một ngày, nếu không card báo 0 đồng trong
    # khi bảng liệt kê ba hồ sơ. Xem docstring của hàm đó.
    #
    # Mốc neo của card 3 KHÔNG dùng chung ngày báo cáo của doanh thu: thu ngân chạy
    # realtime, còn RPA quét hồ sơ theo mẻ — hai mốc lệch nhau vài ngày là chuyện
    # bình thường, gộp chung sẽ làm card RPA rỗng vào đúng những ngày nó có việc để báo.

    def rui_ro_theo_khoa(self, ngay: str) -> list[dict] | None:
        """Tiền rủi ro xuất toán trong NGÀY ĐỐI SOÁT `ngay`, tách theo khoa.

        `kq_ra_soat <> 'OK'` là điều kiện BẮT BUỘC (bẫy #7): `so_tien_rui_ro` của
        hồ sơ đã sửa xong vẫn còn giá trị cũ trong cột, cộng trần cả cột là báo
        động cho những hồ sơ không còn vấn đề gì.

        Trả kèm `tong_chi` để service tính được tỷ lệ lệch của khoa ("Khoa Nội-01
        lệch 1,2%") — tỷ lệ phải chia cho chi phí của CHÍNH những hồ sơ đó, không
        phải cho doanh thu toàn viện.
        """
        return self._q(
            f"SELECT f.ma_phong_ban, "
            f"       coalesce(p.ten_phong_ban, f.ma_phong_ban) AS ten_phong_ban, "
            f"       sum(f.so_tien_rui_ro) AS rui_ro, "
            f"       sum(f.tong_chi) AS tong_chi, "
            f"       CAST(count(*) AS integer) AS so_ho_so "
            f"FROM {self.t('fact_ra_soat_ho_so_bhyt')} f "
            f"LEFT JOIN {self.t('dim_phong_ban')} p ON p.ma_phong_ban = f.ma_phong_ban "
            f"WHERE f.kq_ra_soat <> '{KQ_OK}' "
            f"  AND date({self.ts('f.time_doi_soat')}) = DATE '{ngay}' "
            f"GROUP BY f.ma_phong_ban, p.ten_phong_ban "
            f"ORDER BY sum(f.so_tien_rui_ro) DESC", None)

    def doi_soat_hai_thang(self) -> list[dict] | None:
        """Tỷ lệ hồ sơ được BHXH CHẤP NHẬN, hai tháng gần nhất CÓ KẾT QUẢ.

        MẪU SỐ LÀ HỒ SƠ ĐÃ CÓ KẾT QUẢ, không phải mọi hồ sơ: hồ sơ chưa gửi và
        đang chờ BHXH trả lời chưa nói được gì về chất lượng đối soát, cho vào mẫu
        số thì tỷ lệ tụt theo tốc độ nộp hồ sơ chứ không theo chất lượng.

        Neo theo THÁNG CỦA MỐC NHẬN KẾT QUẢ (`time_BHXH_tra_ket_qua`) — cột đó viết
        hoa trong spec nhưng Trino trả tên đã hạ chữ thường, nên SQL viết
        `time_bhxh_tra_ket_qua` KHÔNG bọc nháy kép (bẫy #8).
        """
        moc = self.ts("f.time_bhxh_tra_ket_qua")
        return self._q(
            f"SELECT format_datetime({moc}, 'yyyy-MM') AS thang, "
            f"       CAST(count(*) AS integer) AS tong, "
            f"       CAST(count_if(f.trang_thai_hien_tai = '{TT_CHAP_NHAN}') AS integer) "
            f"            AS chap_nhan "
            f"FROM {self.t('fact_ra_soat_ho_so_bhyt')} f "
            f"WHERE f.time_bhxh_tra_ket_qua IS NOT NULL "
            f"GROUP BY format_datetime({moc}, 'yyyy-MM') "
            f"ORDER BY 1 DESC LIMIT 2", None)
