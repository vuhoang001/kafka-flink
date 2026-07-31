"""Truy vấn /staff — bảng "Giám sát Tuân thủ & Hoạt động Nhân sự Lâm sàng"."""

from ...common.repository import BaseNhanSuRepository


class StaffRepository(BaseNhanSuRepository):
    """MỘT CÂU cho cả bảng, `dim_nhan_vien` đứng BÊN TRÁI.

    Vì sao LEFT JOIN chứ không INNER: bảng này là DANH SÁCH NHÂN SỰ, không phải
    danh sách người có KPI. Người mới vào chưa được chấm kỳ nào, người chưa nộp
    giờ CME, người chưa khai chứng chỉ — tất cả vẫn phải hiện ra, đúng là với ô
    trống. Dùng INNER thì họ BIẾN MẤT khỏi bảng giám sát tuân thủ, tức là đúng
    những người cần bị giám sát nhất lại không nằm trong danh sách. Cùng bẫy
    `dashboard/common/repository.py: bed_occupancy` ghi lại với khoa trống.

    CHỌN CCHN MỚI NHẤT BẰNG `max_by`, không phải `max()` trên từng cột: một người
    có thể có nhiều tờ CCHN (cấp lại, gia hạn). `max(ngay_het_han)` cùng
    `max(co_con_hieu_luc)` là lấy hai cột TỪ HAI DÒNG KHÁC NHAU — ngày của tờ mới
    còn cờ hiệu lực của tờ cũ, và không có gì báo. `max_by(x, ngay_het_han)` lấy
    đúng cột của đúng dòng có hạn xa nhất.

    HAI MỐC THÁNG KHÁC NHAU cho KPI và CME (xem `_thang_cme_moi_sql`): hai bảng
    nộp theo hai nhịp, ép chung một mốc thì tháng nào CME chưa nộp là cả cột CME
    rỗng trong khi số cũ vẫn còn nguyên giá trị.
    """

    def staff(self, ma_phong_ban=None, trang_thai=None) -> list[dict] | None:
        dieu_kien = ""
        if ma_phong_ban:
            dieu_kien += f" AND n.ma_khoa = '{ma_phong_ban}'"
        # Lọc theo mã trạng thái của dim (TT01..TT10), không theo ON/OFF/LEAVE:
        # ba mã kia là NGÔN NGỮ CỦA FRONT-END, do service gộp lại (xem
        # `common/status.py: ma_trang_thai_fe`). Đẩy phép gộp xuống SQL thì bảng
        # chi tiết mất luôn trạng thái thật và không lấy lại được.
        if trang_thai:
            dieu_kien += f" AND k.ma_trang_thai_hoat_dong = '{trang_thai}'"

        return self._q(
            f"SELECT n.ma_nhan_vien, n.ten_nhan_vien, n.vai_tro, "
            f"       n.ma_khoa AS ma_phong_ban, p.ten_phong_ban, "
            f"       k.kpi_phan_tram, k.kpi_muc_tieu, "
            f"       CAST(k.thang_key AS integer) AS thang_kpi, "
            f"       k.ma_trang_thai_hoat_dong AS ma_trang_thai, "
            f"       tt.ten_trang_thai, "
            f"       coalesce(tt.la_vang_mat, false) AS la_vang_mat, "
            f"       CAST(cme.so_gio_tich_luy AS integer) AS so_gio_cme, "
            f"       CAST(cme.dinh_muc_gio AS integer) AS dinh_muc_cme, "
            f"       cc.ngay_het_han AS cchn_ngay_het_han, "
            f"       CAST({self._con_lai_sql('cc.ngay_het_han')} AS integer) "
            f"            AS cchn_con_lai, "
            f"       cc.co_con_hieu_luc AS cchn_con_hieu_luc "
            f"FROM {self.t('dim_nhan_vien')} n "
            f"LEFT JOIN {self.t('dim_phong_ban')} p ON p.ma_phong_ban = n.ma_khoa "
            f"LEFT JOIN {self.t('fact_kpi_van_hanh')} k "
            f"       ON k.ma_nhan_vien = n.ma_nhan_vien "
            f"      AND k.thang_key = {self._thang_moi_sql()} "
            f"LEFT JOIN {self.t('dim_trang_thai_lam_viec')} tt "
            f"       ON tt.ma_trang_thai = k.ma_trang_thai_hoat_dong "
            f"LEFT JOIN {self.t('fact_cme_tich_luy')} cme "
            f"       ON cme.ma_nhan_vien = n.ma_nhan_vien "
            f"      AND cme.thang_key = {self._thang_cme_moi_sql()} "
            f"LEFT JOIN ("
            f"    SELECT ma_nhan_vien, "
            f"           max(ngay_het_han) AS ngay_het_han, "
            f"           max_by(co_con_hieu_luc, ngay_het_han) AS co_con_hieu_luc "
            f"    FROM {self.t('dim_chung_chi_hanh_nghe')} "
            f"    WHERE ma_loai_chung_chi = 'CCHN' "
            f"    GROUP BY ma_nhan_vien"
            f") cc ON cc.ma_nhan_vien = n.ma_nhan_vien "
            f"WHERE true{dieu_kien} "
            # Xếp KPI THẤP NHẤT LÊN ĐẦU (chưa chấm thì lên trước nữa): đây là bảng
            # GIÁM SÁT, thứ cần nhìn trước là người chưa đạt. Sắp theo tên thì
            # người có vấn đề nằm rải rác giữa 56 dòng.
            f"ORDER BY k.kpi_phan_tram ASC NULLS FIRST, n.ten_nhan_vien", None)
