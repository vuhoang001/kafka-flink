"""Truy vấn /kpis — số thật từ silver luồng ingest."""

from ...common.repository import BasePhauThuatRepository


class OrKpisRepository(BasePhauThuatRepository):
    def so_phong_mo(self) -> int | None:
        """Tổng phòng mổ vật lý — đếm trên DIM, không phải trên fact.

        Đếm distinct `ma_phong_mo` của fact thì phòng nào hôm nay không mổ ca nào
        sẽ biến mất, và "số phòng mổ của bệnh viện" tụt xuống theo lịch mổ. Đây là
        master data: nó chỉ đổi khi bệnh viện xây thêm phòng.
        """
        rows = self._q(
            f"SELECT CAST(count(*) AS integer) AS n FROM {self.t('dim_phong_mo')}", None)
        return rows[0]["n"] if rows else None

    def trang_thai_phong(self) -> list[dict] | None:
        """Đếm phòng theo trạng thái tại ngày báo cáo — cho trend của card.

        Cùng quy tắc với /operating-rooms (xem or_rooms/repository.py), chỉ khác là
        gom lại thành đếm. CỐ Ý dùng chung một định nghĩa: card nói "3 đang mổ" mà
        bảng bên dưới hiện 4 phòng đang mổ thì cả hai đều mất tin cậy.
        """
        return self._q(
            f"WITH ca_hom_nay AS ("
            f"    SELECT f.ma_phong_mo, f.ma_trang_thai_phong_mo, f.time_ket_thuc_phau_thuat, "
            f"           row_number() OVER (PARTITION BY f.ma_phong_mo "
            f"                              ORDER BY {self.ts('f.time_bat_dau_phau_thuat')} DESC) AS rn, "
            f"           count_if(f.time_ket_thuc_phau_thuat IS NULL) "
            f"               OVER (PARTITION BY f.ma_phong_mo) AS so_ca_mo_do "
            f"    FROM {self.t('fact_phau_thuat')} f "
            f"    WHERE {self._trong_ngay_bao_cao()}"
            f"), phong AS ("
            f"    SELECT p.ma_phong_mo, "
            # Ca chưa đóng thắng mã trạng thái (bẫy #4 ở common/repository.py).
            f"           CASE WHEN c.so_ca_mo_do > 0 THEN 3 "
            f"                ELSE c.ma_trang_thai_phong_mo END AS ma_trang_thai "
            f"    FROM {self.t('dim_phong_mo')} p "
            f"    LEFT JOIN ca_hom_nay c ON c.ma_phong_mo = p.ma_phong_mo AND c.rn = 1"
            f") "
            f"SELECT tt.ten_trang_thai_phong_mo AS trang_thai, "
            f"       CAST(count(*) AS integer) AS so_phong "
            f"FROM phong "
            f"LEFT JOIN {self.t('dim_trang_thai_phong_mo')} tt "
            f"       ON tt.ma_trang_thai_phong_mo = phong.ma_trang_thai "
            f"GROUP BY tt.ten_trang_thai_phong_mo", None)

    def ca_mo_hom_nay(self) -> dict | None:
        """3 con số của card ca mổ, trong MỘT câu.

        `da_thuc_hien` = ca đã đóng (có mốc kết thúc), `dang_mo` = ca chưa đóng.

        ⚠️ "Tổng ca THEO LỊCH" mà spec muốn làm mẫu số thì CHƯA CÓ NGUỒN: HIS không
        đẩy ca đã lên lịch nhưng chưa vào phòng, `fact_phau_thuat` chỉ có ca ĐÃ BẮT
        ĐẦU. Nên `tong_ca` ở đây là tổng ca đã bắt đầu trong ngày — service nói rõ
        điều đó trong nhãn, đừng để người đọc hiểu thành tiến độ so với lịch mổ.
        """
        rows = self._q(
            f"SELECT CAST(count_if(f.time_ket_thuc_phau_thuat IS NOT NULL) AS integer) AS da_thuc_hien, "
            f"       CAST(count_if(f.time_ket_thuc_phau_thuat IS NULL) AS integer) AS dang_mo, "
            f"       CAST(count(*) AS integer) AS tong_ca "
            f"FROM {self.t('fact_phau_thuat')} f "
            f"WHERE {self._trong_ngay_bao_cao()}", None)
        return rows[0] if rows else None

    def tai_bien_tu_vong(self) -> dict | None:
        """Đếm ca tai biến & tử vong tại ngày báo cáo.

        `<> 0` chứ không `IS NOT NULL` — mã 0 = "Không", xem bẫy #2 ở
        common/repository.py. Đây là lỗi tốn tiền nhất của module này nếu viết sai:
        card sẽ báo 100% ca có tai biến mà vẫn HTTP 200.
        """
        rows = self._q(
            f"SELECT CAST(count_if(f.ma_tt_tai_bien <> 0) AS integer) AS tai_bien, "
            f"       CAST(count_if(f.ma_tinh_trang_tv <> 0) AS integer) AS tu_vong, "
            f"       CAST(count(*) AS integer) AS tong_ca "
            f"FROM {self.t('fact_phau_thuat')} f "
            f"WHERE {self._trong_ngay_bao_cao()}", None)
        return rows[0] if rows else None
