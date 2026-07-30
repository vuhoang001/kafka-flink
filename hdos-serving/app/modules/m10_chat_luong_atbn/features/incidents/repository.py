"""Truy vấn /incidents — bảng Sự cố y khoa trong tháng."""

from ...common.repository import BaseChatLuongRepository


class IncidentsRepository(BaseChatLuongRepository):
    """Sổ sự cố y khoa, neo theo THÁNG GHI NHẬN.

    KHÔNG dùng `cte_ky` như hai nghiệp vụ kia: `fact_su_co_y_khoa` cố ý không có
    `ma_ky` (sự cố ghi nhận theo thời điểm, không theo kỳ nộp báo cáo), nên tháng
    neo phải suy từ `max(time_ghi_nhan_su_co)`.

    JOIN LỆCH TÊN — `f.ma_trang_thai_rca = r.ma_trang_thai`. Viết
    `r.ma_trang_thai_rca` là join vào cột không tồn tại; và tên cột phải viết CHỮ
    THƯỜNG KHÔNG NHÁY KÉP (Trino trả tên đã hạ chữ thường).

    LEFT JOIN sang dim trạng thái, không INNER: sự cố vừa báo cáo mà chưa mở hồ sơ
    RCA thì `ma_trang_thai_RCA` là NULL — đó chính là dòng cần nhìn nhất, INNER
    JOIN làm nó biến mất.
    """

    def _tu_dau(self, dk: str) -> str:
        return (
            f"FROM {self.t('fact_su_co_y_khoa')} f "
            f"LEFT JOIN {self.t('dim_loai_su_co')} l "
            f"  ON l.ma_loai_su_co = f.ma_loai_su_co "
            f"LEFT JOIN {self.t('dim_trang_thai_rca')} r "
            f"  ON r.ma_trang_thai = f.ma_trang_thai_rca "
            f"LEFT JOIN {self.t('dim_phong_ban')} d ON d.ma_phong_ban = f.ma_phong_ban "
            f"{dk}"
        )

    def _dieu_kien(self, thang: str | None, ma_loai: str | None,
                   ma_trang_thai: str | None) -> str:
        """Fragment WHERE dùng CHUNG cho câu lấy dòng và câu đếm."""
        dk = [self._trong_thang_sql(thang)]
        if ma_loai:
            dk.append(f"f.ma_loai_su_co = '{ma_loai}'")
        if ma_trang_thai:
            dk.append(f"f.ma_trang_thai_rca = '{ma_trang_thai}'")
        return f"WHERE {' AND '.join(dk)} "

    def danh_sach(self, thang, ma_loai, ma_trang_thai,
                  limit: int, offset: int) -> list[dict] | None:
        """Một TRANG. Sắp: NẶNG TRƯỚC, rồi mới nhất trước.

        `l.ma_loai_su_co DESC` cho NC3 → NC0 (mã sắp chuỗi đúng chiều nghiêm trọng
        vì chỉ có một chữ số). Hồ sơ nặng phải nằm ở trang đầu; sắp thuần theo thời
        gian thì một ca NC3 tuần trước bị đẩy xuống dưới chục near-miss hôm qua.

        `la_qua_han` tính TRONG SQL vì nó so với "bây giờ" của engine — tính ở
        Python thì phải so giờ máy chủ ứng dụng với timestamp không zone của dữ
        liệu, đúng cái bẫy đã ghi ở `bay_gio()`.
        """
        da_dong = "coalesce(r.la_da_dong, false)"
        return self._q(
            f"SELECT f.id_su_co, f.phan_loai_su_co, f.ma_loai_su_co, "
            f"       l.loai_su_co_decs, f.mo_ta_su_co, "
            f"       f.ma_phong_ban, coalesce(d.ten_phong_ban, f.ma_phong_ban) AS ten_phong_ban, "
            f"       f.ma_trang_thai_rca AS ma_trang_thai, r.mo_ta_trang_thai_rca, "
            f"       {da_dong} AS da_dong, "
            f"       {self.ts('f.time_ghi_nhan_su_co')} AS time_ghi_nhan, "
            f"       {self.ts('f.time_deadline_xu_ly')} AS time_deadline, "
            f"       (NOT {da_dong} "
            f"        AND {self.ts('f.time_deadline_xu_ly')} < {self.bay_gio()}) AS la_qua_han "
            f"{self._tu_dau(self._dieu_kien(thang, ma_loai, ma_trang_thai))}"
            f"ORDER BY f.ma_loai_su_co DESC, {self.ts('f.time_ghi_nhan_su_co')} DESC, f.id_su_co "
            f"OFFSET {offset} LIMIT {limit}", None)

    def dem(self, thang, ma_loai, ma_trang_thai) -> dict | None:
        """Tổng dòng khớp bộ lọc + số hồ sơ QUÁ HẠN chưa đóng.

        Con số quá hạn đếm trên CÙNG bộ lọc với danh sách: lọc một khoa mà cảnh
        báo "5 hồ sơ quá hạn" vẫn là của toàn viện thì người dùng đi tìm 5 dòng
        không có trong bảng.
        """
        da_dong = "coalesce(r.la_da_dong, false)"
        rows = self._q(
            f"SELECT CAST(count(*) AS integer) AS tong, "
            f"       CAST(count_if(NOT {da_dong} "
            f"            AND {self.ts('f.time_deadline_xu_ly')} < {self.bay_gio()}) "
            f"            AS integer) AS qua_han "
            f"{self._tu_dau(self._dieu_kien(thang, ma_loai, ma_trang_thai))}", None)
        return rows[0] if rows else None
