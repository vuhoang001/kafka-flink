"""Truy vấn /hai — biểu đồ Kiểm soát nhiễm khuẩn theo chỉ tiêu."""

from ...common.repository import KY_THANG, NGUONG_SQL, BaseChatLuongRepository


class HaiChartRepository(BaseChatLuongRepository):
    def theo_chi_tieu(self, ma_ky: str | None) -> list[dict] | None:
        """Mỗi CHỈ TIÊU một dòng: tổng tử số, tổng mẫu số, ngưỡng áp dụng, điểm TB.

        ĐI TỪ DANH MỤC, LEFT JOIN sang fact — chỉ tiêu không được nộp số trong kỳ
        vẫn phải hiện trên biểu đồ (cột rỗng nói "chưa nộp", cột biến mất nói
        "không tồn tại"). Đây cũng là điều kiện để đường ngưỡng vẽ được cho chỉ
        tiêu chưa có số.

        GỘP TỬ VÀ MẪU, không `avg(g.ty_le)`: một chỉ tiêu giám sát ở nhiều khoa,
        và trung bình cộng tỷ lệ các khoa KHÔNG bằng tỷ lệ toàn viện. Phép chia
        làm ở service, sau khi đã có tổng.

        `avg(g.diem_danh_gia)` thì NGƯỢC LẠI là đúng: điểm tự đánh giá là thang
        1–5 do phòng KSNK chấm cho từng khoa, trung bình cộng của chúng là một
        khái niệm có nghĩa. Hai cột cạnh nhau, hai cách gộp khác nhau — đây là chỗ
        dễ sửa nhầm nhất trong câu này.
        """
        loc_ky = (f"AND g.ma_ky = '{ma_ky}' " if ma_ky
                  else "AND g.ma_ky = (SELECT ma_ky FROM ky WHERE rn = 1) ")
        return self._q(
            f"WITH {self.cte_ky('fact_giam_sat_nhiem_khuan', KY_THANG)} "
            f"SELECT c.ma_chi_tieu_ksnk AS ma_chi_tieu, c.ten_chi_tieu_ksnk AS ten_chi_tieu, "
            f"       c.nhom_chi_tieu, c.don_vi_tinh, c.chieu_tot, c.he_so_quy_doi, "
            f"       c.ten_tu_so, c.ten_mau_so, "
            f"       CAST(coalesce(sum(g.so_ca_nhiem_khuan), 0) AS integer) AS tu_so, "
            f"       CAST(coalesce(sum(g.so_ngay_nguy_co), 0) AS integer) AS mau_so, "
            f"       {NGUONG_SQL} AS nguong, "
            f"       c.nguong_khuyen_cao_who, c.nguong_noi_bo, "
            f"       avg(g.diem_danh_gia) AS diem, "
            f"       CAST(count(g.ma_phong_ban) AS integer) AS so_khoa "
            f"FROM {self.t('dim_chi_tieu_ksnk')} c "
            f"LEFT JOIN {self.t('fact_giam_sat_nhiem_khuan')} g "
            f"  ON g.ma_chi_tieu_ksnk = c.ma_chi_tieu_ksnk {loc_ky}"
            f"GROUP BY c.id_chi_tieu_ksnk, c.ma_chi_tieu_ksnk, c.ten_chi_tieu_ksnk, "
            f"         c.nhom_chi_tieu, c.don_vi_tinh, c.chieu_tot, c.he_so_quy_doi, "
            f"         c.ten_tu_so, c.ten_mau_so, c.nguong_khuyen_cao_who, c.nguong_noi_bo "
            f"ORDER BY c.id_chi_tieu_ksnk", None)
