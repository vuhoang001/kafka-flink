"""Truy vấn /departments — công suất giường theo khoa, tính THẲNG từ silver ingest."""

from ...common.repository import BaseNoiTruRepository


class DepartmentsRepository(BaseNoiTruRepository):
    def bed_occupancy_silver(self) -> list[dict]:
        """Công suất giường theo khoa từ silver luồng ingest.

        beds     = số giường (dim_giuong_benh) mà khoa đó đang kê.
        occupied = số giường đang có người nằm = có sự kiện CÒN MỞ
                   (`time_ket_thuc_nam IS NULL`).

        Khoa của MỖI giường suy từ sự kiện MỚI NHẤT của giường đó
        (`fact_giuong_thay_doi`), vì `dim_giuong_benh` không mang cột khoa. Với ca
        chuyển khoa, giường thuộc về khoa NƠI ĐANG NẰM (sự kiện gần nhất) — đúng
        nghĩa "giường hiện ở khoa nào". Giường chưa từng có sự kiện → '(chưa xác định)'.

        `bor_pct` + `type` do service gắn qua `gold.with_bor`, nên ở đây chỉ trả
        name/beds/occupied (đã ép integer cho khớp schema). ORDER BY tỉ lệ lấp đầy
        giảm dần để khoa nóng nhất lên đầu như trên UI.
        """
        fgt = self.silver.table("fact_giuong_thay_doi")
        return self._q(
            f"WITH giuong_khoa AS ("
            f"  SELECT ma_giuong_benh, ma_phong_ban FROM ("
            f"    SELECT ma_giuong_benh, ma_phong_ban, "
            f"           row_number() OVER (PARTITION BY ma_giuong_benh "
            f"                              ORDER BY time_bat_dau_nam DESC, thay_doi_giuong_id DESC) rn "
            f"    FROM {fgt}"
            f"  ) WHERE rn = 1"
            f"), dang_nam AS ("
            f"  SELECT DISTINCT ma_giuong_benh FROM {fgt} WHERE time_ket_thuc_nam IS NULL"
            f") "
            f"SELECT coalesce(pb.ten_phong_ban, '(chưa xác định)') AS name, "
            f"       CAST(count(*) AS integer)                AS beds, "
            f"       CAST(count(n.ma_giuong_benh) AS integer) AS occupied "
            f"FROM {self.silver.table('dim_giuong_benh')} g "
            f"LEFT JOIN giuong_khoa k ON k.ma_giuong_benh = g.ma_giuong_benh "
            f"LEFT JOIN {self.silver.table('dim_phong_ban')} pb ON pb.ma_phong_ban = k.ma_phong_ban "
            f"LEFT JOIN dang_nam n ON n.ma_giuong_benh = g.ma_giuong_benh "
            f"GROUP BY coalesce(pb.ten_phong_ban, '(chưa xác định)') "
            # 100.0 * chứ không phải 1.0 *: nhân trước cho ra decimal scale rộng để
            # 0.75 và 0.833 không cùng làm tròn về 0.8 rồi hoà, đảo thứ tự khoa.
            f"ORDER BY 100.0 * count(n.ma_giuong_benh) / count(*) DESC", [])
