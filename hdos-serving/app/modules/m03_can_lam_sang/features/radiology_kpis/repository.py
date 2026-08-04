"""Truy vấn /radiology/kpis — số thật từ silver luồng ingest.

⚠️ `fact_cdha` nối sang nhóm modality bằng cột `ma_modality`, KHÔNG phải
`ma_nhom_dv_cdha` như SQL mẫu trong spec viết. Bảng silver đã đăng ký lên Polaris
với tên `ma_modality`; viết theo spec thì Trino báo "column not found", `query_or`
nuốt lỗi và cả 3 card CĐHA im lặng về 0.
"""

from ...common.repository import MODALITY_CT, BaseClsRepository


class RadiologyKpisRepository(BaseClsRepository):
    def chi_dinh_theo_modality(self) -> list[dict] | None:
        """Số ca CĐHA chỉ định trong ngày báo cáo, tách theo nhóm (CT / MRI / X-quang).

        LEFT JOIN: ca có modality lạ vẫn phải vào TỔNG (gom nhóm 'Khác'), nếu không
        thì tổng nhỏ hơn thực tế mà không có dấu hiệu gì.
        """
        return self._q(
            f"SELECT coalesce(m.ten_nhom_dv_cdha, 'Khác') AS nhom, "
            f"       CAST(count(*) AS integer) AS so_ca "
            f"FROM {self.t('fact_cdha')} f "
            f"LEFT JOIN {self.t('dim_nhom_dv_cdha')} m "
            f"       ON m.ma_nhom_dv_cdha = f.ma_modality "
            f"WHERE date({self.ts('f.t_chi_dinh')}) = "
            f"      {self._ngay_neo('fact_cdha')} "
            f"GROUP BY coalesce(m.ten_nhom_dv_cdha, 'Khác') "
            f"ORDER BY count(*) DESC", None)

    def tat_ct(self) -> dict | None:
        """TAT trung bình của CT tại ngày báo cáo, tính bằng PHÚT.

        Mốc là CHỈ ĐỊNH → TRẢ KẾT QUẢ, theo đúng công thức spec
        (`DATEDIFF(MI, t_chi_dinh, t_tra_kq)`) — khác hẳn TAT xét nghiệm vốn tính từ
        lúc lấy mẫu. Ở đây thời gian bệnh nhân chờ tới lượt chụp ĐƯỢC TÍNH vào, vì
        hàng chờ chụp chính là thứ phòng CĐHA phải điều phối.

        (Spec tự mâu thuẫn ở chỗ này: dòng mô tả `t_thuc_hien` ghi "bắt đầu TAT
        CĐHA" nhưng công thức cuối bảng lại dùng `t_chi_dinh`. Theo công thức, vì đó
        là thứ khớp với con số ví dụ và với ý nghĩa vận hành.)
        """
        rows = self._q(
            f"SELECT CAST(round(avg(date_diff('minute', {self.ts('f.t_chi_dinh')}, "
            f"                                {self.ts('f.t_tra_kq')}))) AS integer) AS tat_phut, "
            f"       CAST(count(*) AS integer) AS so_ca "
            f"FROM {self.t('fact_cdha')} f "
            f"JOIN {self.t('dim_nhom_dv_cdha')} m ON m.ma_nhom_dv_cdha = f.ma_modality "
            f"WHERE m.ten_nhom_dv_cdha = '{MODALITY_CT}' "
            # TAT chỉ tính trên ca ĐÃ TRẢ KẾT QUẢ THẬT — xem `da_xay_ra`.
            f"  AND {self.da_xay_ra('f.t_tra_kq')} AND {self.da_xay_ra('f.t_chi_dinh')} "
            f"  AND date({self.ts('f.t_tra_kq')}) = "
            f"      {self._ngay_neo('fact_cdha')}", None)
        return rows[0] if rows else None

    def hang_cho_ct(self) -> int | None:
        """Số ca CT đã chỉ định nhưng CHƯA thực hiện — hàng chờ tại thời điểm hiện tại.

        KHÔNG lọc ngày, đúng spec ("Realtime"): ca chỉ định từ hôm qua chưa chụp thì
        vẫn đang xếp hàng, và đó chính là ca cần chú ý nhất.
        """
        rows = self._q(
            f"SELECT CAST(count(*) AS integer) AS so_ca "
            f"FROM {self.t('fact_cdha')} f "
            f"JOIN {self.t('dim_nhom_dv_cdha')} m ON m.ma_nhom_dv_cdha = f.ma_modality "
            f"WHERE m.ten_nhom_dv_cdha = '{MODALITY_CT}' "
            # Hàng chờ = đã chỉ định THẬT và chưa chụp THẬT: ca mang mốc chụp ở
            # tương lai vẫn đang xếp hàng, đọc bằng `IS NULL` thì nó biến mất.
            f"  AND {self.da_xay_ra('f.t_chi_dinh')} "
            f"  AND {self.chua_xay_ra('f.t_thuc_hien')}", None)
        return rows[0]["so_ca"] if rows else None

    def pacs_storage(self) -> dict | None:
        """Ảnh chụp dung lượng PACS mới nhất.

        Sắp theo (date_key, time_key) — PHẢI cả hai: một ngày có nhiều mốc giờ, sắp
        mỗi date_key thì Trino trả mốc giờ tuỳ ý trong ngày đó.
        """
        rows = self._q(
            f"SELECT dung_luong_da_dung_gb, tong_dung_luong_gb, ty_le_su_dung, "
            f"       date_key, time_key "
            f"FROM {self.t('fact_pacs_storage')} "
            f"ORDER BY date_key DESC, time_key DESC LIMIT 1", None)
        return rows[0] if rows else None
