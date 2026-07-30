"""Truy vấn /insurance-claims — bảng Hồ sơ BHYT đang xử lý trong tháng."""

from ...common.repository import TT_CHAP_NHAN, BaseTaiChinhRepository


class InsuranceClaimsRepository(BaseTaiChinhRepository):
    """Hồ sơ CHƯA HOÀN TẤT (`trang_thai_hien_tai <> 'CHAP_NHAN'`), neo theo THÁNG.

    NEO THEO THÁNG CỦA MỐC ĐỐI SOÁT, không theo tháng nhận kết quả: hồ sơ chưa
    hoàn tất thì phần lớn CHƯA CÓ mốc nhận kết quả, neo vào cột đó là loại sạch
    đúng những dòng bảng này sinh ra để hiện.
    """

    def thang_neo(self) -> str | None:
        """Tháng đối soát mới nhất ('2026-07'). None nếu chưa đọc được/bảng rỗng."""
        rows = self._q(
            f"SELECT format_datetime(max({self.ts('f.time_doi_soat')}), 'yyyy-MM') AS m "
            f"FROM {self.t('fact_ra_soat_ho_so_bhyt')} f", None)
        return rows[0]["m"] if rows and rows[0]["m"] else None

    def _dieu_kien(self, thang: str | None, trang_thai: str | None,
                   khoa: str | None) -> str:
        dk = [f"f.trang_thai_hien_tai <> '{TT_CHAP_NHAN}'"]
        if thang:
            dk.append(f"date_trunc('month', {self.ts('f.time_doi_soat')}) "
                      f"= date_trunc('month', DATE '{thang}-01')")
        if trang_thai:
            dk.append(f"f.trang_thai_hien_tai = '{trang_thai}'")
        if khoa:
            dk.append(f"f.ma_phong_ban = '{khoa}'")
        return f"WHERE {' AND '.join(dk)} "

    def danh_sach(self, thang, trang_thai, khoa,
                  limit: int, offset: int) -> list[dict] | None:
        """Một TRANG. Sắp: CHỜ LÂU NHẤT LÊN ĐẦU.

        `time_gui_ho_so ASC NULLS LAST` — hồ sơ gửi sớm nhất mà chưa có kết quả là
        hồ sơ tồn đọng lâu nhất, phải nằm trang đầu. Hồ sơ CHƯA GỬI xuống cuối
        (NULLS LAST): chúng chưa nằm ở phía cơ quan bảo hiểm nên không tính là tồn
        đọng, và đẩy chúng lên đầu sẽ che mất những hồ sơ thật sự cần giục.
        """
        return self._q(
            f"{self.ho_so_select()}"
            f"{self.ho_so_tu_dau(self._dieu_kien(thang, trang_thai, khoa))}"
            f"ORDER BY {self.ts('f.time_gui_ho_so')} ASC NULLS LAST, f.ma_ho_so "
            f"OFFSET {offset} LIMIT {limit}", None)

    def tong_hop(self, thang, trang_thai, khoa) -> dict | None:
        """Tổng dòng + tổng tiền đang treo, trên CÙNG bộ lọc với danh sách.

        `tong_de_nghi` là số tiền ĐANG CHỜ BHXH duyệt — con số ban giám đốc hỏi
        đầu tiên khi nhìn bảng này ("chúng ta đang treo bao nhiêu tiền ở bảo hiểm").
        """
        rows = self._q(
            f"SELECT CAST(count(*) AS integer) AS tong, "
            f"       coalesce(sum(f.bhxh_de_nghi_tt), 0) AS tong_de_nghi, "
            f"       coalesce(sum(f.so_tien_rui_ro), 0) AS tong_rui_ro "
            f"{self.ho_so_tu_dau(self._dieu_kien(thang, trang_thai, khoa))}", None)
        return rows[0] if rows else None

    def theo_trang_thai(self, thang) -> list[dict] | None:
        """Đếm hồ sơ chưa hoàn tất theo trạng thái — cho dải chip lọc trên bảng.

        ĐI TỪ DIM, LEFT JOIN sang fact: trạng thái không có hồ sơ nào trong tháng
        vẫn phải hiện chip với số 0. Đi từ fact thì chip biến mất, và "không có"
        trông y hệt "bộ lọc hỏng" (bài học `su_co_theo_muc` của M10).
        """
        dk = ""
        if thang:
            dk = (f" AND date_trunc('month', {self.ts('f.time_doi_soat')}) "
                  f"= date_trunc('month', DATE '{thang}-01')")
        return self._q(
            f"SELECT s.ma_trang_thai_bhyt AS ma_trang_thai, s.mo_ta_trang_thai, "
            f"       CAST(count(f.ma_ho_so) AS integer) AS so_luong "
            f"FROM {self.t('dim_trang_thai_hs_bhyt')} s "
            f"LEFT JOIN {self.t('fact_ra_soat_ho_so_bhyt')} f "
            f"  ON f.trang_thai_hien_tai = s.ma_trang_thai_bhyt{dk} "
            f"WHERE s.ma_trang_thai_bhyt <> '{TT_CHAP_NHAN}' "
            f"GROUP BY s.ma_trang_thai_bhyt, s.mo_ta_trang_thai "
            f"ORDER BY count(f.ma_ho_so) DESC, s.ma_trang_thai_bhyt", None)
