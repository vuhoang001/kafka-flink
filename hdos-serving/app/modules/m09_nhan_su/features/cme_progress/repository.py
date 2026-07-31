"""Truy vấn /cme/progress — tab "Credentialing & CME", phần CME progress."""

from ...common.repository import BaseNhanSuRepository


class CmeProgressRepository(BaseNhanSuRepository):
    """Giờ CME tích luỹ của KỲ MỚI NHẤT, một dòng một nhân viên.

    `dim_nhan_vien` ĐỨNG BÊN TRÁI, cùng lý do với bảng /staff: người CHƯA NỘP giờ
    CME nào là đúng người cần xuất hiện đầu bảng tiến độ CME. INNER JOIN thì họ
    biến mất và bảng chỉ còn những người đã học — một báo cáo tuân thủ chỉ chứa
    người tuân thủ.

    KHÔNG TỰ TÍNH `phan_tram_hoan_thanh` TRONG SQL: tỷ lệ suy ra từ hai cột ngay
    cạnh (`so_gio_tich_luy` / `dinh_muc_gio`), và nó được tính MỘT chỗ duy nhất ở
    `common/status.py: phan_tram_cme` để bảng giám sát (/staff) và tab CME không
    bao giờ tô hai màu khác nhau cho cùng một người.
    """

    def progress(self, nhan_vien=None) -> list[dict] | None:
        dieu_kien = ""
        if nhan_vien:
            dieu_kien = (f" AND (n.ma_nhan_vien = '{nhan_vien}' "
                         f"      OR lower(n.ten_nhan_vien) LIKE lower('%{nhan_vien}%'))")

        return self._q(
            f"SELECT n.ma_nhan_vien, n.ten_nhan_vien, n.vai_tro, "
            f"       n.ma_khoa AS ma_phong_ban, p.ten_phong_ban, "
            f"       CAST(c.thang_key AS integer) AS thang_key, "
            f"       CAST(c.so_gio_tich_luy AS integer) AS so_gio_tich_luy, "
            f"       CAST(c.dinh_muc_gio AS integer) AS dinh_muc_gio, "
            f"       c.so_hieu_cc_dt, c.ngay_cap_cc_dt, "
            f"       c.id_chung_chi_hanh_nghe, "
            f"       cc.ngay_het_han AS cchn_ngay_het_han "
            f"FROM {self.t('dim_nhan_vien')} n "
            f"LEFT JOIN {self.t('dim_phong_ban')} p ON p.ma_phong_ban = n.ma_khoa "
            f"LEFT JOIN {self.t('fact_cme_tich_luy')} c "
            f"       ON c.ma_nhan_vien = n.ma_nhan_vien "
            f"      AND c.thang_key = {self._thang_cme_moi_sql()} "
            # Chứng chỉ mà giờ CME này gia hạn cho — join theo ID nên không cần
            # `max_by` như bảng /staff (ở đây fact đã trỏ đích danh một tờ).
            f"LEFT JOIN {self.t('dim_chung_chi_hanh_nghe')} cc "
            f"       ON cc.id_chung_chi = c.id_chung_chi_hanh_nghe "
            f"WHERE true{dieu_kien} "
            # Tiến độ THẤP NHẤT lên đầu; người chưa nộp giờ nào lên trước nữa.
            f"ORDER BY (CAST(c.so_gio_tich_luy AS double) "
            f"          / nullif(c.dinh_muc_gio, 0)) ASC NULLS FIRST, "
            f"         n.ten_nhan_vien", None)
