"""Truy vấn /kpis — 3 card của màn Chất lượng & ATNB, mỗi card một nhịp kỳ riêng."""

from ...common.repository import (
    DIEM_HOP_LE_SQL,
    HAI_HE_SO,
    HAI_LOC_SQL,
    KY_QUY,
    KY_THANG,
    TOAN_VIEN,
    BaseChatLuongRepository,
)


class QualityKpisRepository(BaseChatLuongRepository):
    def diem_83_hai_ky(self) -> list[dict] | None:
        """Điểm TB 83 tiêu chí của KỲ HIỆN HÀNH và KỲ LIỀN TRƯỚC — MỘT câu.

        Một câu chứ không hai, vì cùng một phép gộp trên cùng một bảng: tách ra
        thì hai câu có thể trôi khác nhau khi ai đó sửa điều kiện lọc ở một chỗ mà
        quên chỗ kia — và card sẽ báo một mức chênh lệch không có thật.

        `count(...)` trả về SỐ TIÊU CHÍ ĐÃ VÀO MẪU SỐ, không phải 83. Đưa lên card
        là cách duy nhất để người đọc biết "4.2" đang tính trên bao nhiêu tiêu chí
        — kỳ đang chạy chấm dở thì hai kỳ có mẫu số khác nhau, và so hai con số
        khác mẫu số mà không nói ra là mời người ta hiểu sai.

        `max(t.diem_toi_da)` — thang điểm đọc TỪ DIM. Cả bộ 2.0 đều thang 5, nhưng
        hard-code 5 ở giao diện thì phiên bản sau đổi thang là sai toàn màn hình.
        """
        return self._q(
            f"WITH {self.cte_ky('fact_danh_gia_tieu_chi_chat_luong', KY_QUY)} "
            f"SELECT ky.rn, ky.ma_ky, ky.ten_ky, "
            f"       avg(f.diem_danh_gia) AS diem_tb, "
            f"       CAST(count(f.ma_tieu_chi) AS integer) AS so_tieu_chi, "
            f"       CAST(max(t.diem_toi_da) AS integer) AS diem_toi_da "
            f"FROM ky "
            f"JOIN {self.t('fact_danh_gia_tieu_chi_chat_luong')} f ON f.ma_ky = ky.ma_ky "
            f"JOIN {self.t('dim_tieu_chi_chat_luong')} t ON t.ma_tieu_chi = f.ma_tieu_chi "
            f"WHERE ky.rn <= 2 "
            f"  AND f.ma_phong_ban = '{TOAN_VIEN}' "
            f"  AND {DIEM_HOP_LE_SQL} "
            f"GROUP BY ky.rn, ky.ma_ky, ky.ten_ky "
            f"ORDER BY ky.rn", None)

    def su_co_theo_muc(self, thang: str | None = None) -> list[dict] | None:
        """Số sự cố trong tháng, TÁCH THEO 4 MỨC NC0–NC3.

        ĐI TỪ DIM, LEFT JOIN sang fact (cùng bài học `dim_thuoc_vtyt` bên M07):
        tháng không có ca NC3 nào thì mức đó vẫn phải hiện với số 0. Đi từ fact thì
        card NC3 BIẾN MẤT khỏi màn hình, và "không có" trông y hệt "hỏng".

        Điều kiện tháng nằm trong mệnh đề ON, KHÔNG trong WHERE: đưa vào WHERE là
        LEFT JOIN thoái hoá thành INNER JOIN và mất đúng cái vừa nói trên.
        """
        return self._q(
            f"SELECT l.ma_loai_su_co, l.loai_su_co_decs, "
            f"       CAST(count(f.id_su_co) AS integer) AS so_luong "
            f"FROM {self.t('dim_loai_su_co')} l "
            f"LEFT JOIN {self.t('fact_su_co_y_khoa')} f "
            f"  ON f.ma_loai_su_co = l.ma_loai_su_co "
            f" AND {self._trong_thang_sql(thang)} "
            f"GROUP BY l.ma_loai_su_co, l.loai_su_co_decs "
            f"ORDER BY l.ma_loai_su_co", None)

    def hai_hai_ky(self) -> list[dict] | None:
        """HAI Rate tổng hợp của THÁNG hiện hành và tháng liền trước.

        GỘP TỬ VÀ MẪU rồi mới chia (ở service) — KHÔNG `avg(ty_le)`: tỷ lệ là số
        phi cộng, trung bình cộng tỷ lệ các khoa không bằng tỷ lệ toàn viện.

        `HAI_LOC_SQL` giữ phép chia trong CÙNG MỘT ĐƠN VỊ MẪU SỐ — xem bẫy #5 ở
        `common/repository.py`. Không có điều kiện đó thì số ca phẫu thuật bị cộng
        vào số ngày-thiết bị và con số ra không có đơn vị nào cả.
        """
        return self._q(
            f"WITH {self.cte_ky('fact_giam_sat_nhiem_khuan', KY_THANG)} "
            f"SELECT ky.rn, ky.ma_ky, ky.ten_ky, "
            f"       CAST(sum(g.so_ca_nhiem_khuan) AS integer) AS tu_so, "
            f"       CAST(sum(g.so_ngay_nguy_co) AS integer) AS mau_so, "
            f"       {HAI_HE_SO} AS he_so "
            f"FROM ky "
            f"JOIN {self.t('fact_giam_sat_nhiem_khuan')} g ON g.ma_ky = ky.ma_ky "
            f"JOIN {self.t('dim_chi_tieu_ksnk')} c "
            f"  ON c.ma_chi_tieu_ksnk = g.ma_chi_tieu_ksnk "
            f"WHERE ky.rn <= 2 AND {HAI_LOC_SQL} "
            f"GROUP BY ky.rn, ky.ma_ky, ky.ten_ky "
            f"ORDER BY ky.rn", None)
