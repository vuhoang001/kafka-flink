"""Truy vấn /operating-rooms — trạng thái từng phòng mổ."""

from ...common.repository import BasePhauThuatRepository


class OrRoomsRepository(BasePhauThuatRepository):
    def phong_mo(self) -> list[dict] | None:
        """Một dòng cho MỖI phòng trong dim, kèm ca đang mổ (nếu có).

        Đi từ `dim_phong_mo` ra chứ không từ fact: phòng hôm nay không mổ ca nào
        vẫn phải hiện trên màn hình — "OR-08 sẵn sàng" là thông tin điều phối viên
        cần, còn phòng biến mất khỏi danh sách thì trông như bệnh viện mất phòng.

        BA MỐI QUAN HỆ, ĐỪNG GỘP:
          · `dang_mo`  — ca CHƯA ĐÓNG trong phòng. Quyết định trạng thái "Đang mổ"
            và là nguồn của 3 cột dịch vụ / bác sĩ / thời gian còn lại.
          · `gan_nhat` — ca gần nhất trong ngày. Chỉ dùng để lấy trạng thái phòng
            SAU ca đó (Vệ sinh / Sẵn sàng).
          · phòng không khớp cả hai → trạng thái mặc định, các cột ca để NULL.

        Ba cột của ca CHỈ lấy từ `dang_mo`: cột spec đặt tên là "dịch vụ đang thực
        hiện", điền ca vừa mổ xong vào đó thì màn hình báo phòng đang mổ trong khi
        nó đang lau dọn.

        `row_number` ở nhánh `dang_mo` không thừa: về lý thuyết một phòng có thể
        sót ca cũ chưa đóng (quên bấm kết thúc). Lấy ca mới nhất — nếu không, một
        phòng ra hai dòng và bảng trên màn hình dài hơn số phòng thật.
        """
        return self._q(
            f"WITH ca_hom_nay AS ("
            f"    SELECT f.* FROM {self.t('fact_phau_thuat')} f "
            f"    WHERE {self._trong_ngay_bao_cao()}"
            f"), dang_mo AS ("
            f"    SELECT * FROM ("
            f"        SELECT c.*, row_number() OVER (PARTITION BY c.ma_phong_mo "
            f"                   ORDER BY {self.ts('c.time_bat_dau_phau_thuat')} DESC) AS rn "
            f"        FROM ca_hom_nay c WHERE c.time_ket_thuc_phau_thuat IS NULL"
            f"    ) WHERE rn = 1"
            f"), gan_nhat AS ("
            f"    SELECT * FROM ("
            f"        SELECT c.*, row_number() OVER (PARTITION BY c.ma_phong_mo "
            f"                   ORDER BY {self.ts('c.time_bat_dau_phau_thuat')} DESC) AS rn "
            f"        FROM ca_hom_nay c"
            f"    ) WHERE rn = 1"
            f") "
            f"SELECT p.ma_phong_mo, p.ten_phong_mo, "
            f"       tt.ten_trang_thai_phong_mo AS trang_thai, "
            f"       dm.ca_phau_thuat_id, "
            f"       dm.ten_dich_vu, "
            f"       dm.benh_nhan_ten, "
            f"       bs.ten_nhan_vien AS bac_si_chinh, "
            f"       CAST({self.ts('dm.time_bat_dau_phau_thuat')} AS varchar) AS bat_dau, "
            # Thời gian còn lại = ngưỡng chuẩn của dịch vụ − số phút đã mổ. ÂM =
            # ca đã quá giờ chuẩn; đó là số cần hiện, không phải lỗi để kẹp về 0.
            f"       CAST(dm.time_tieu_chuan_phau_thuat "
            f"            - date_diff('minute', {self.ts('dm.time_bat_dau_phau_thuat')}, "
            f"                        {self.bay_gio()}) AS integer) AS con_lai_phut "
            f"FROM {self.t('dim_phong_mo')} p "
            f"LEFT JOIN dang_mo  dm ON dm.ma_phong_mo = p.ma_phong_mo "
            f"LEFT JOIN gan_nhat gn ON gn.ma_phong_mo = p.ma_phong_mo "
            f"LEFT JOIN {self.t('dim_trang_thai_phong_mo')} tt "
            # Ca chưa đóng THẮNG mã trạng thái ghi trong ca (bẫy #4).
            f"       ON tt.ma_trang_thai_phong_mo = CASE WHEN dm.ca_phau_thuat_id IS NOT NULL "
            f"                                          THEN 3 ELSE gn.ma_trang_thai_phong_mo END "
            f"LEFT JOIN {self.t('dim_nhan_vien')} bs ON bs.ma_nhan_vien = dm.bac_si_pt "
            f"ORDER BY p.ma_phong_mo", None)
