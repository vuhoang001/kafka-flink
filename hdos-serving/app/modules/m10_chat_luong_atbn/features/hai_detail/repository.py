"""Truy vấn /hai/detail — drill-down card "HAI Rate", chi tiết theo KHOA."""

from ...common.repository import KY_THANG, BaseChatLuongRepository


class HaiDetailRepository(BaseChatLuongRepository):
    """Grain của bảng này = ĐÚNG grain của fact: 1 chỉ tiêu × 1 kỳ × 1 khoa.

    Không gộp gì cả, khác /hai (gộp mọi khoa về mỗi chỉ tiêu một dòng). Người mở
    drill-down cần thấy KHOA NÀO đang kéo tỷ lệ lên — gộp mất là mất luôn câu trả
    lời đó.

    `ma_phong_ban` có thể là 'TOAN_VIEN' (chỉ tiêu chấm cấp viện), không có trong
    `dim_phong_ban` ⇒ phải LEFT JOIN và `coalesce` tên hiển thị. INNER JOIN ở đây
    làm biến mất đúng hai chỉ tiêu quan trọng nhất (HAI_CHUNG và vệ sinh tay).
    """

    def _tu_dau(self, loc: str) -> str:
        return (
            f"FROM {self.t('fact_giam_sat_nhiem_khuan')} g "
            f"JOIN {self.t('dim_chi_tieu_ksnk')} c "
            f"  ON c.ma_chi_tieu_ksnk = g.ma_chi_tieu_ksnk "
            f"LEFT JOIN {self.t('dim_phong_ban')} d ON d.ma_phong_ban = g.ma_phong_ban "
            f"JOIN ky ON ky.ma_ky = g.ma_ky "
            f"{loc}"
        )

    def _dieu_kien(self, ma_ky: str | None, ma_phong_ban: str | None,
                   ma_chi_tieu: str | None) -> str:
        """Fragment WHERE. Gom vào MỘT hàm để câu đếm và câu lấy dòng luôn dùng
        CÙNG điều kiện — hai chỗ viết tay hai lần là kiểu lỗi mà phân trang phơi
        ra ngay: tổng báo 9 nhưng lật hết trang chỉ ra 7 dòng."""
        dk = [f"g.ma_ky = '{ma_ky}'" if ma_ky else "ky.rn = 1"]
        if ma_phong_ban:
            dk.append(f"g.ma_phong_ban = '{ma_phong_ban}'")
        if ma_chi_tieu:
            dk.append(f"g.ma_chi_tieu_ksnk = '{ma_chi_tieu}'")
        return f"WHERE {' AND '.join(dk)} "

    def danh_sach(self, ma_ky, ma_phong_ban, ma_chi_tieu,
                  limit: int, offset: int) -> list[dict] | None:
        """Một TRANG. Sắp: vượt ngưỡng lên đầu (thứ cần xử lý ở trang 1), rồi theo
        thứ tự danh mục chỉ tiêu, rồi mã khoa.

        `dat_nguong` trong ORDER BY lấy CỘT BÊN GỬI chứ không tính lại: sắp xếp
        chỉ cần "đại khái đúng thứ tự ưu tiên", còn con số hiển thị thì service
        tính lại từ tử/mẫu. Nếu bên gửi để trống cờ đó thì dòng rơi xuống cuối —
        chấp nhận được, và `nulls last` nói rõ điều đó thay vì để engine tự quyết.
        """
        return self._q(
            f"WITH {self.cte_ky('fact_giam_sat_nhiem_khuan', KY_THANG)} "
            f"SELECT g.ma_phong_ban, coalesce(d.ten_phong_ban, g.ma_phong_ban) AS ten_phong_ban, "
            f"       c.ma_chi_tieu_ksnk AS ma_chi_tieu, c.ten_chi_tieu_ksnk AS ten_chi_tieu, "
            f"       c.nhom_chi_tieu, c.don_vi_tinh, c.chieu_tot, c.he_so_quy_doi, "
            f"       c.ten_tu_so, c.ten_mau_so, "
            f"       g.so_ca_nhiem_khuan AS tu_so, g.so_ngay_nguy_co AS mau_so, "
            f"       g.ty_le AS ty_le_ben_gui, "
            f"       coalesce(g.nguong_ap_dung, c.nguong_noi_bo, c.nguong_khuyen_cao_who) "
            f"           AS nguong, "
            f"       g.diem_danh_gia AS diem, g.ghi_chu, ky.ma_ky, ky.ten_ky "
            f"{self._tu_dau(self._dieu_kien(ma_ky, ma_phong_ban, ma_chi_tieu))}"
            f"ORDER BY g.dat_nguong ASC NULLS LAST, c.id_chi_tieu_ksnk, g.ma_phong_ban "
            f"OFFSET {offset} LIMIT {limit}", None)

    def dem(self, ma_ky, ma_phong_ban, ma_chi_tieu) -> dict | None:
        """Tổng dòng khớp bộ lọc + tử/mẫu gộp của đúng tập đang lọc.

        Tử/mẫu gộp để giao diện ghi được "9 ca / 5.530 ngày-nguy cơ" ngay trên đầu
        bảng — con số đó phải đi từ CÙNG bộ lọc với các dòng bên dưới, nếu không
        người dùng lọc một khoa mà tổng vẫn là toàn viện.
        """
        rows = self._q(
            f"WITH {self.cte_ky('fact_giam_sat_nhiem_khuan', KY_THANG)} "
            f"SELECT CAST(count(*) AS integer) AS tong, "
            f"       CAST(coalesce(sum(g.so_ca_nhiem_khuan), 0) AS integer) AS tu_so, "
            f"       CAST(coalesce(sum(g.so_ngay_nguy_co), 0) AS integer) AS mau_so "
            f"{self._tu_dau(self._dieu_kien(ma_ky, ma_phong_ban, ma_chi_tieu))}", None)
        return rows[0] if rows else None
