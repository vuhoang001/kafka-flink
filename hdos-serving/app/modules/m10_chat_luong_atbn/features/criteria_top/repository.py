"""Truy vấn /byt-criteria — biểu đồ "83 tiêu chí BYT: Top N cần cải thiện"."""

from ...common.repository import (
    DIEM_HOP_LE_SQL,
    KY_QUY,
    TOAN_VIEN,
    BaseChatLuongRepository,
)


class CriteriaTopRepository(BaseChatLuongRepository):
    def top_can_cai_thien(self, ma_ky: str | None, limit: int) -> list[dict] | None:
        """N tiêu chí ĐIỂM THẤP NHẤT của một kỳ.

        `ma_ky` đã qua `safe_str` + kiểm tồn tại ở service; None ⇒ lấy kỳ hiện hành
        qua CTE `ky`.

        ORDER BY có khoá phụ `t.id_tieu_chi` — không phải để đẹp mà vì TẤT ĐỊNH:
        hàng chục tiêu chí cùng điểm 3, thiếu khoá phụ thì mỗi lần gọi ra một Top
        10 khác nhau, và người dùng thấy danh sách "cần cải thiện" nhảy múa giữa
        hai lần F5.

        Sắp phụ theo `id_tieu_chi` chứ KHÔNG theo `ma_tieu_chi`: mã là chuỗi nên
        "C10.1" đứng ngay sau "C1.1" và trước "C2.1" — sai thứ tự của chính văn bản
        QĐ6858. `id_tieu_chi` giữ đúng thứ tự công bố (đây là công dụng thật của
        cột surrogate đó, xem chú thích M10 trong ingest/schemas.py).
        """
        return self._q(
            f"WITH {self.cte_ky('fact_danh_gia_tieu_chi_chat_luong', KY_QUY)} "
            f"SELECT f.ma_tieu_chi, t.ten_tieu_chi, t.ma_phan, p.ten_phan, t.ma_chuong, "
            f"       f.diem_danh_gia AS diem, t.diem_toi_da, f.nguon_du_lieu, f.ghi_chu, "
            f"       ky.ma_ky, ky.ten_ky "
            f"FROM {self.t('fact_danh_gia_tieu_chi_chat_luong')} f "
            f"JOIN {self.t('dim_tieu_chi_chat_luong')} t ON t.ma_tieu_chi = f.ma_tieu_chi "
            f"LEFT JOIN {self.t('dim_phan_tieu_chi_cl')} p ON p.ma_phan = t.ma_phan "
            f"JOIN ky ON ky.ma_ky = f.ma_ky "
            + (f"WHERE f.ma_ky = '{ma_ky}' " if ma_ky else "WHERE ky.rn = 1 ")
            + f"  AND f.ma_phong_ban = '{TOAN_VIEN}' "
            f"  AND {DIEM_HOP_LE_SQL} "
            f"ORDER BY f.diem_danh_gia ASC, t.id_tieu_chi "
            f"LIMIT {limit}", None)
