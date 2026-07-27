"""Truy vấn /supplies — kiểm kê vật tư phòng mổ."""

from ...common.repository import BasePhauThuatRepository


class OrSuppliesRepository(BasePhauThuatRepository):
    def kiem_ke(self, tu_ngay: str | None = None, den_ngay: str | None = None) -> list[dict] | None:
        """Tổng số lượng vật tư ĐÃ DÙNG trong khoảng ngày, gom theo mặt hàng.

        BẮT BUỘC JOIN `fact_phau_thuat`: `fact_vat_tu_phau_thuat` không có cột ngày
        (bẫy #3 ở common/repository.py), ngày của dòng vật tư là ngày của ca mổ.

        `so_ca` đi kèm `so_luong` là có lý do: "441 miếng gạc" chỉ đọc được khi biết
        nó rải trên bao nhiêu ca. Một mặt hàng nhảy vọt về số lượng mà số ca không
        đổi là dấu hiệu khác hẳn với cả hai cùng tăng.

        Tên vật tư lấy từ FACT (`v.ten_vat_tu`, snapshot lúc dùng) chứ không từ dim:
        danh mục đổi tên về sau thì báo cáo của ngày cũ vẫn phải in đúng tên lúc đó.
        Dim chỉ dùng để lấy `nhom_vat_tu`.
        """
        return self._q(
            f"SELECT v.ma_vat_tu, "
            f"       max(v.ten_vat_tu) AS ten_vat_tu, "
            f"       max(vt.nhom_vat_tu) AS nhom_vat_tu, "
            f"       max(dv.dvt_ten) AS don_vi, "
            f"       CAST(sum(v.so_luong) AS integer) AS so_luong, "
            f"       CAST(count(DISTINCT v.ca_phau_thuat_id) AS integer) AS so_ca "
            f"FROM {self.t('fact_vat_tu_phau_thuat')} v "
            f"JOIN {self.t('fact_phau_thuat')} f "
            f"     ON f.ca_phau_thuat_id = v.ca_phau_thuat_id "
            f"LEFT JOIN {self.t('dim_vat_tu')} vt ON vt.ma_vat_tu = v.ma_vat_tu "
            f"LEFT JOIN {self.t('dim_dvt')} dv ON dv.dvt_ma = v.dvt_ma "
            f"WHERE {self._khoang_ngay(tu_ngay, den_ngay)} "
            f"GROUP BY v.ma_vat_tu "
            f"ORDER BY sum(v.so_luong) DESC", None)

    def _khoang_ngay(self, tu_ngay: str | None, den_ngay: str | None) -> str:
        """Fragment WHERE cho khoảng ngày. Không truyền gì → đúng ngày báo cáo."""
        ngay = f"date({self.ts('f.time_bat_dau_phau_thuat')})"
        if not tu_ngay and not den_ngay:
            return f"{ngay} = {self._ngay_neo()}"
        moc = []
        if tu_ngay:
            moc.append(f"{ngay} >= DATE '{tu_ngay}'")
        if den_ngay:
            moc.append(f"{ngay} <= DATE '{den_ngay}'")
        return " AND ".join(moc)
