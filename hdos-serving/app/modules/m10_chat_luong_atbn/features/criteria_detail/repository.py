"""Truy vấn /byt-criteria/detail — drill-down card "83 tiêu chí BYT"."""

from ...common.repository import (
    CO_HIEU_LUC_SQL,
    KY_QUY,
    TOAN_VIEN,
    BaseChatLuongRepository,
)


class CriteriaDetailRepository(BaseChatLuongRepository):
    """Bảng ĐẦY ĐỦ 83 tiêu chí của một kỳ, phân trang.

    KHÁC /byt-criteria (Top N) Ở MỘT ĐIỀU KIỆN: ở đây KHÔNG lọc `co_du_lieu` và
    KHÔNG lọc `diem_danh_gia IS NOT NULL`. Người mở drill-down cần thấy CẢ những
    tiêu chí chưa chấm / không áp dụng — đó thường là lý do họ mở ra. Vẫn lọc
    `ban_ghi_hieu_luc` vì bản ghi đã bị thay thế thì không còn là sự thật nào cả.

    Hệ quả phải nhớ: TỔNG số dòng ở đây (83) KHÁC mẫu số của điểm trung bình trên
    card (chỉ những tiêu chí có số liệu). Service ghi rõ cả hai con số.
    """

    def _tu_dau(self, ma_ky_sql: str) -> str:
        return (
            f"FROM {self.t('fact_danh_gia_tieu_chi_chat_luong')} f "
            f"JOIN {self.t('dim_tieu_chi_chat_luong')} t ON t.ma_tieu_chi = f.ma_tieu_chi "
            f"LEFT JOIN {self.t('dim_phan_tieu_chi_cl')} p ON p.ma_phan = t.ma_phan "
            f"JOIN ky ON ky.ma_ky = f.ma_ky "
            f"{ma_ky_sql}"
            f"  AND f.ma_phong_ban = '{TOAN_VIEN}' "
            f"  AND {CO_HIEU_LUC_SQL} "
        )

    def _dieu_kien_ky(self, ma_ky: str | None) -> str:
        return f"WHERE f.ma_ky = '{ma_ky}' " if ma_ky else "WHERE ky.rn = 1 "

    def _loc_phan(self, ma_phan: str | None) -> str:
        return f"AND t.ma_phan = '{ma_phan}' " if ma_phan else ""

    def danh_sach(self, ma_ky: str | None, ma_phan: str | None,
                  limit: int, offset: int) -> list[dict] | None:
        """Một TRANG của bảng, sắp theo ĐÚNG thứ tự công bố của QĐ6858.

        `ORDER BY t.id_tieu_chi` — thứ tự trong văn bản. Sắp theo `ma_tieu_chi`
        (chuỗi) thì C10.1 chen vào giữa C1.1 và C2.1, và người đối chiếu với biên
        bản giấy sẽ không tìm thấy dòng mình cần.
        """
        return self._q(
            f"WITH {self.cte_ky('fact_danh_gia_tieu_chi_chat_luong', KY_QUY)} "
            f"SELECT f.ma_tieu_chi, t.ten_tieu_chi, t.ma_phan, p.ten_phan, t.ma_chuong, "
            f"       t.ten_chuong, f.diem_danh_gia AS diem, t.diem_toi_da, "
            f"       f.co_du_lieu, f.nguon_du_lieu, f.ghi_chu, ky.ma_ky, ky.ten_ky "
            f"{self._tu_dau(self._dieu_kien_ky(ma_ky))}"
            f"{self._loc_phan(ma_phan)}"
            f"ORDER BY t.id_tieu_chi "
            f"OFFSET {offset} LIMIT {limit}", None)

    def dem(self, ma_ky: str | None, ma_phan: str | None) -> dict | None:
        """Tổng dòng khớp bộ lọc + số tiêu chí ĐÃ VÀO MẪU SỐ trung bình.

        Hai con số trong MỘT câu, cùng điều kiện lọc với câu lấy dòng. Đếm bằng câu
        riêng viết tay là kiểu lỗi mà phân trang phơi ra ngay: tổng báo 83 nhưng
        lật hết trang chỉ ra 80 dòng.
        """
        rows = self._q(
            f"WITH {self.cte_ky('fact_danh_gia_tieu_chi_chat_luong', KY_QUY)} "
            f"SELECT CAST(count(*) AS integer) AS tong, "
            f"       CAST(count_if(coalesce(f.co_du_lieu, true) "
            f"                     AND f.diem_danh_gia IS NOT NULL) AS integer) AS co_diem, "
            f"       avg(CASE WHEN coalesce(f.co_du_lieu, true) THEN f.diem_danh_gia END) "
            f"           AS diem_tb "
            f"{self._tu_dau(self._dieu_kien_ky(ma_ky))}"
            f"{self._loc_phan(ma_phan)}", None)
        return rows[0] if rows else None
