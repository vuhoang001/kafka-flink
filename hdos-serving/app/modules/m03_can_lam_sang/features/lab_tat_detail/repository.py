"""Truy vấn /lab/tat-detail — từng ca đã trả kết quả, kèm TAT của chính ca đó.

Drill-down của 2 card "TAT Huyết học TB" / "TAT Sinh hóa TB". Card cho con số
trung bình, bảng này cho biết trung bình đó do những ca nào tạo ra — ca chậm nhất
lên đầu, vì đó là thứ kéo trung bình lên.
"""

from ...common.repository import BaseClsRepository


class TatDetailRepository(BaseClsRepository):
    def tat_tung_ca(self, ngay: str | None = None) -> list[dict] | None:
        """Ca có kết quả TRẢ trong một ngày, kèm TAT từng ca.

        PHẢI KHỚP TỪNG ĐIỀU KIỆN với `tat_theo_nhom_xn()` (câu sinh ra con số trên
        card lẫn biểu đồ /lab/tat), nếu không bảng chi tiết sẽ đếm ra số ca khác
        con số "9 ca · ngày 27/07" ghi ngay trên card:

          * TAT = date_diff('minute', t_lay_mau, t_tra_kq) — mốc bắt đầu là LẤY MẪU
            chứ không phải chỉ định (quãng bệnh nhân đi từ phòng khám xuống phòng
            lấy máu không phải lỗi của phòng xét nghiệm).
          * Cả hai mốc phải ĐÃ XẢY RA — `da_xay_ra()`, không phải `IS NOT NULL`.
          * JOIN (KHÔNG phải LEFT JOIN) vào dim_xet_nghiem/dim_nhom_xn. Ngược hẳn
            với `/lab/pending-samples` — ở đó LEFT JOIN mới đúng vì card "Mẫu đang
            xử lý" cũng LEFT JOIN. Ở đây card TAT dùng JOIN, nên ca có mã XN ngoài
            danh mục KHÔNG được đếm; LEFT JOIN sẽ làm bảng nhiều hơn card.
          * NEO THEO `date(t_chi_dinh)`, ĐÚNG NHƯ CARD (sửa 04/08/2026).

        VỀ CÁI NEO — ĐÃ LỆCH MỘT LẦN, ĐỪNG ĐỔI LẠI. Câu này từng lọc
        `date(t_tra_kq) = <ngày neo>` trong khi `tat_theo_nhom_xn()` (câu sinh con
        số trên card) đã đổi sang `date(t_chi_dinh)`. Hai vế là HAI CỘT KHÁC NHAU,
        nên card và drawer đo hai tập khác nhau: đo trên .60 ngày 04/08/2026, card
        "TAT Vi sinh TB" ghi 11 ca còn drawer mở ra chỉ liệt kê 5 — 6 ca chênh lệch
        là mẫu nuôi cấy trả kết quả sang hôm sau, rụng khỏi drawer.

        Tệ hơn con số lệch: 6 ca bị loại là 6 ca CHẬM NHẤT, nên `tat_trung_binh` của
        drawer tụt còn 348 phút trong khi card ghi 1046 — người mở drawer để tìm ca
        chậm thì không bao giờ thấy chúng. Chỉ số chất lượng tự làm đẹp chính nó,
        đúng cái bẫy mà `tat_theo_nhom_xn()` đã ghi chú và tránh được.

        Hệ quả phải biết: bảng nay có thể chứa ca TRẢ KẾT QUẢ SANG NGÀY KHÁC (Vi
        sinh ủ tới 48 giờ). Đó là chủ ý — đo ĐÚNG MỘT LÔ mẫu vào trong ngày — nên
        cột `ngay_tra_kq` vẫn trả về để giao diện nói rõ ca nào trả ngày nào.

        Ngày truyền vào đã được service kiểm định dạng YYYY-MM-DD trước khi tới đây,
        nên nối vào SQL là an toàn; các bộ lọc còn lại (nhóm) vẫn lọc trong Python.

        CỐ Ý KHÔNG dùng cột `f.tat_phut` bên gửi tính sẵn: tính thẳng từ 2 mốc thì
        không phụ thuộc việc bên gửi có điền cột đó hay không — cùng lý do đã ghi ở
        `tat_theo_nhom_xn()`. Vẫn trả kèm `tat_phut_nguon` để đối chiếu định kỳ.
        """
        moc_ngay = f"date '{ngay}'" if ngay else self._ngay_neo("fact_ket_qua_xn")
        return self._q(
            f"SELECT CAST(f.id_kq_xn AS varchar)               AS id, "
            f"       f.ma_benh_nhan                            AS ma_benh_nhan, "
            f"       coalesce(bn.ten_benh_nhan, f.ma_benh_nhan) AS ten_benh_nhan, "
            f"       f.ma_xn                                   AS ma_xn, "
            f"       x.ten_xn                                  AS ten_xn, "
            f"       n.ten_nhom_xn                             AS ten_nhom_xn, "
            f"       ts.ten_trang_thai                         AS ten_trang_thai, "
            f"       CAST(date_diff('minute', {self.ts('f.t_lay_mau')}, "
            f"                      {self.ts('f.t_tra_kq')}) AS integer) AS tat_phut, "
            f"       CAST(n.tat_tieu_chuan_phut AS integer)    AS tat_tieu_chuan_phut, "
            f"       CAST(f.tat_phut AS integer)               AS tat_phut_nguon, "
            f"       CAST(date({self.ts('f.t_tra_kq')}) AS varchar) AS ngay_tra_kq, "
            # Ngày CHỈ ĐỊNH — cột neo của cả card lẫn drawer, nên service phải lấy
            # từ đây để hiện đúng ngày trên DatePicker. Lấy `ngay_tra_kq` là sai:
            # dòng đầu bảng là ca CHẬM NHẤT, ngày trả của nó có thể là hôm sau.
            f"       CAST(date({self.ts('f.t_chi_dinh')}) AS varchar) AS ngay_chi_dinh, "
            f"       CAST({self.ts('f.t_lay_mau')} AS varchar) AS t_lay_mau, "
            f"       CAST({self.ts('f.t_tra_kq')} AS varchar)  AS t_tra_kq "
            f"FROM {self.t('fact_ket_qua_xn')} f "
            f"LEFT JOIN {self.t('dim_benh_nhan')} bn ON bn.ma_benh_nhan = f.ma_benh_nhan "
            # ⚠️ f.ma_xn ↔ x.ma_dv_xn — lệch tên. JOIN chứ không LEFT JOIN: xem trên.
            f"JOIN {self.t('dim_xet_nghiem')} x ON x.ma_dv_xn = f.ma_xn "
            f"JOIN {self.t('dim_nhom_xn')} n ON n.ma_nhom_xn = x.ma_nhom_xn "
            # Trạng thái XN THẬT theo danh mục. LEFT JOIN + `loai = 'XN'`: danh mục
            # dùng chung XN/CĐHA nên thiếu điều kiện loai sẽ nhân đôi dòng khi hai
            # loại trùng mã — cùng cái bẫy đã ghi ở /lab/pending-samples.
            f"LEFT JOIN {self.t('dim_trang_thai_cls')} ts "
            f"       ON ts.ma_trang_thai = f.ma_trang_thai_cls AND ts.loai = 'XN' "
            f"WHERE {self.da_xay_ra('f.t_tra_kq')} AND {self.da_xay_ra('f.t_lay_mau')} "
            f"  AND date({self.ts('f.t_chi_dinh')}) = {moc_ngay} "
            f"ORDER BY date_diff('minute', {self.ts('f.t_lay_mau')}, "
            f"                   {self.ts('f.t_tra_kq')}) DESC", None)
