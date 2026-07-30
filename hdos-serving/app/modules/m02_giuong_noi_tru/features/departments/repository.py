"""Truy vấn /departments — công suất giường theo khoa, tính THẲNG từ silver ingest."""

from ...common.repository import BaseNoiTruRepository


class DepartmentsRepository(BaseNoiTruRepository):
    def bed_occupancy_silver(self) -> list[dict]:
        """Công suất giường theo khoa từ silver luồng ingest.

        beds     = `dim_phong_ban.so_giuong` — số giường KHAI BÁO của khoa.
        occupied = số GIƯỜNG (distinct) đang có người nằm tại khoa đó = có sự kiện
                   giường CÒN MỞ (`time_ket_thuc_nam IS NULL`).

        ⚠️ SONG TRÙNG CÓ CHỦ Ý với `modules/dashboard/common/repository.py:
        bed_occupancy()` — biểu đồ "Công suất giường theo khoa" xuất hiện ở CẢ M02
        lẫn Executive Dashboard, hai bên phải ra cùng con số. Sửa công thức ở đây thì
        phải sửa cả bên kia. (Hai module giữ SQL riêng vì mỗi module có bộ Source
        riêng để đổi nguồn/test độc lập — cùng lý do `m02/common/repository.py` song
        trùng với `app/shared/gold.py`.)

        ── ĐỔI MẪU SỐ 30/07/2026: TRƯỚC ĐÂY SUY KHOA TỪ SỰ KIỆN GIƯỜNG ─────────────
        Bản cũ lấy 50 giường vật lý của `dim_giuong_benh` rồi gán khoa cho từng
        giường theo SỰ KIỆN MỚI NHẤT của nó (`row_number() ... ORDER BY
        time_bat_dau_nam DESC`), giường chưa từng có sự kiện thì rơi vào
        '(chưa xác định)'. Ba vấn đề, đo trên .60:

        1. MẪU SỐ TRÔI. Khoa của một giường là "nơi nó được dùng lần cuối", nên một
           giường khai báo cho Tim mạch mà lần cuối dùng ở Cấp cứu sẽ bị tính là
           giường của Cấp cứu. Mẫu số từng khoa nhảy theo lịch sử chuyển giường —
           trong khi "số giường kế hoạch" đúng nghĩa phải là con số ỔN ĐỊNH.
        2. SINH DÒNG RÁC. Có 1 giường chưa từng có sự kiện → hiện thành dòng
           '(chưa xác định) 0/1' trên UI, không phải khoa nào cả.
        3. LỆCH MÀN DASHBOARD. Hệ quả của (1)+(2): Tim mạch ra 3/5 = 60% ở M02 nhưng
           3/6 = 50% ở dashboard, dù TỬ SỐ hai bên giống hệt nhau.

        Nay dùng `so_giuong` — đúng chữ spec "Tổng số giường được khai báo theo khoa",
        ổn định, và không còn dòng '(chưa xác định)'.

        Lọc `p.so_giuong > 0`: khoa ngoại trú (Khám bệnh) không kê giường, để lẫn vào
        thì mẫu số phình lên và tỷ lệ toàn viện tụt giả tạo.

        KHÔNG lọc `loai_su_kien_giuong_id = 1`: ca chuyển giường thì sự kiện đang mở
        của họ là loại 2 (Đổi giường), lọc = 1 sẽ bỏ sót đúng các giường đó. Sự kiện
        Giải phóng (loại 3) luôn có `time_ket_thuc_nam` nên không lẫn vào đây.

        DIM đứng bên TRÁI nên khoa trống vẫn ra dòng occupied = 0 (giữ nguyên số cột
        trên biểu đồ). Điều kiện `time_ket_thuc_nam IS NULL` nằm trong ĐIỀU KIỆN JOIN
        chứ không phải WHERE: đặt ở WHERE thì LEFT JOIN thoái hoá thành INNER JOIN và
        mất đúng các khoa trống vừa nói.

        `bor_pct` + `type` do service gắn qua `gold.with_bor`, nên ở đây chỉ trả
        name/beds/occupied (đã ép integer cho khớp schema). ORDER BY tỉ lệ lấp đầy
        giảm dần để khoa nóng nhất lên đầu như trên UI.
        """
        return self._q(
            f"SELECT p.ten_phong_ban AS name, "
            f"       CAST(p.so_giuong AS integer) AS beds, "
            f"       CAST(count(DISTINCT g.ma_giuong_benh) AS integer) AS occupied "
            f"FROM {self.silver.table('dim_phong_ban')} p "
            f"LEFT JOIN {self.silver.table('fact_giuong_thay_doi')} g "
            f"       ON g.ma_phong_ban = p.ma_phong_ban "
            f"      AND g.time_ket_thuc_nam IS NULL "
            f"WHERE p.so_giuong > 0 "
            f"GROUP BY p.ten_phong_ban, p.so_giuong "
            # 100.0 * chứ không phải 1.0 *: nhân trước cho ra decimal scale rộng để
            # 0.75 và 0.833 không cùng làm tròn về 0.8 rồi hoà, đảo thứ tự khoa.
            f"ORDER BY 100.0 * count(DISTINCT g.ma_giuong_benh) / p.so_giuong DESC", [])
