"""Truy vấn /lab/kpis — số thật từ silver luồng ingest."""

from ...common.repository import BaseClsRepository


class LabKpisRepository(BaseClsRepository):
    def mau_dang_xu_ly(self) -> list[dict] | None:
        """Số mẫu ĐANG XỬ LÝ, tách theo nhóm XN. Một câu cho cả 4 con số của spec
        (tổng + HH + SH + VS) — 4 câu riêng vừa tốn 4 vòng Trino vừa có thể lệch
        nhau nếu dữ liệu đổi giữa chừng.

        "Đang xử lý" = đã lấy mẫu nhưng CHƯA trả kết quả (spec: `t_lay_mau IS NOT
        NULL AND t_tra_kq IS NULL`).

        KHÔNG LỌC NGÀY — có chủ ý, đúng spec ("Realtime"): đây là hàng tồn tại thời
        điểm hiện tại. Mẫu lấy từ hôm qua chưa trả kết quả thì vẫn đang tồn, lọc
        theo ngày sẽ giấu mất đúng những ca chậm nhất — thứ cần nhìn nhất.

        LEFT JOIN chứ không JOIN: mẫu có mã XN không nằm trong danh mục vẫn phải
        được ĐẾM vào tổng (gom vào nhóm 'Khác'), nếu không thì tổng của dashboard
        nhỏ hơn số mẫu thật mà không ai biết vì sao.
        """
        return self._q(
            f"SELECT coalesce(n.ten_nhom_xn, 'Khác') AS nhom, "
            f"       CAST(count(*) AS integer) AS so_mau "
            f"FROM {self.t('fact_ket_qua_xn')} f "
            # ⚠️ f.ma_xn ↔ x.ma_dv_xn — lệch tên (xem common/repository.py).
            f"LEFT JOIN {self.t('dim_xet_nghiem')} x ON x.ma_dv_xn = f.ma_xn "
            f"LEFT JOIN {self.t('dim_nhom_xn')} n ON n.ma_nhom_xn = x.ma_nhom_xn "
            f"WHERE f.t_lay_mau IS NOT NULL AND f.t_tra_kq IS NULL "
            f"GROUP BY coalesce(n.ten_nhom_xn, 'Khác') "
            f"ORDER BY count(*) DESC", None)
