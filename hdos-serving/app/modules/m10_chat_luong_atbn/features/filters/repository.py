"""Truy vấn /filters — giá trị CÓ THẬT để dựng dropdown của màn Chất lượng."""

from ...common.repository import KY_QUY, KY_THANG, BaseChatLuongRepository


class FiltersRepository(BaseChatLuongRepository):
    """Mọi dropdown của màn hình trong MỘT lần gọi.

    Vì sao gom một endpoint thay vì để front-end hard-code: danh mục đổi (thêm
    trạng thái RCA, thêm chỉ tiêu KSNK, sang kỳ mới) thì dropdown đi theo, không
    phải sửa và deploy lại front-end. Đây cũng là cách m07 làm với
    `bo_loc_co_san`, chỉ khác là ở đây nhiều bộ lọc nên tách hẳn một nghiệp vụ.

    KỲ CHỈ LIỆT KÊ KỲ CÓ DỮ LIỆU. Danh mục kỳ thường được khai trước cả năm; đổ
    hết vào dropdown thì người dùng chọn phải một kỳ chưa ai nộp số và thấy màn
    hình trống — trông y hệt lỗi.
    """

    def ky(self, fact: str, loai_ky: str) -> list[dict] | None:
        return self._q(
            f"WITH {self.cte_ky(fact, loai_ky)} "
            f"SELECT ma_ky, ten_ky, loai_ky, rn FROM ky ORDER BY rn", None)

    def phong_ban_ksnk(self) -> list[dict] | None:
        """Khoa CÓ SỐ LIỆU giám sát nhiễm khuẩn, kèm 'TOAN_VIEN'.

        Đi từ FACT chứ không từ `dim_phong_ban`: bệnh viện có 7 khoa nhưng chỉ 5
        khoa được giám sát KSNK — đổ cả 7 vào dropdown là mời người dùng chọn 2
        lựa chọn luôn cho ra bảng rỗng.

        LEFT JOIN sang dim để 'TOAN_VIEN' (không có trong dim) vẫn có nhãn.
        """
        return self._q(
            f"SELECT DISTINCT g.ma_phong_ban, "
            f"       coalesce(d.ten_phong_ban, 'Toàn viện') AS ten_phong_ban "
            f"FROM {self.t('fact_giam_sat_nhiem_khuan')} g "
            f"LEFT JOIN {self.t('dim_phong_ban')} d ON d.ma_phong_ban = g.ma_phong_ban "
            f"ORDER BY 1", None)

    def chi_tieu_ksnk(self) -> list[dict] | None:
        return self._q(
            f"SELECT ma_chi_tieu_ksnk AS ma_chi_tieu, ten_chi_tieu_ksnk AS ten_chi_tieu, "
            f"       nhom_chi_tieu "
            f"FROM {self.t('dim_chi_tieu_ksnk')} ORDER BY id_chi_tieu_ksnk", None)

    def muc_su_co(self) -> list[dict] | None:
        return self._q(
            f"SELECT ma_loai_su_co, loai_su_co_decs "
            f"FROM {self.t('dim_loai_su_co')} ORDER BY ma_loai_su_co", None)

    def trang_thai_rca(self) -> list[dict] | None:
        return self._q(
            f"SELECT ma_trang_thai, mo_ta_trang_thai_rca, coalesce(la_da_dong, false) AS la_da_dong "
            f"FROM {self.t('dim_trang_thai_rca')} ORDER BY ma_trang_thai", None)

    def thang_co_su_co(self, limit: int = 12) -> list[dict] | None:
        """Các tháng CÓ sự cố, mới nhất trước. Sổ sự cố không gắn `ma_ky` nên
        dropdown tháng phải suy từ chính mốc ghi nhận."""
        return self._q(
            f"SELECT DISTINCT format_datetime({self.ts('time_ghi_nhan_su_co')}, 'yyyy-MM') AS thang "
            f"FROM {self.t('fact_su_co_y_khoa')} "
            f"WHERE {self.ts('time_ghi_nhan_su_co')} IS NOT NULL "
            f"ORDER BY 1 DESC LIMIT {limit}", None)

    def phan_tieu_chi(self) -> list[dict] | None:
        return self._q(
            f"SELECT ma_phan, ten_phan, so_tieu_chi "
            f"FROM {self.t('dim_phan_tieu_chi_cl')} ORDER BY ma_phan", None)
