"""Truy vấn /lab/critical-values — kết quả XN ở ngưỡng NGUY KỊCH."""

from ...common.repository import BaseClsRepository


class CriticalValuesRepository(BaseClsRepository):
    def critical_values(self, limit: int) -> list[dict] | None:
        """Danh sách kết quả nguy kịch đã trả trong ngày báo cáo.

        Lọc bằng `f.is_critical` (BOOLEAN bên silver — spec viết `is_critical = 1`
        theo kiểu bit của SQL Server; trên Trino so boolean với số là lỗi kiểu).
        Cột này do ETL đặt: ưu tiên cờ máy trả về, không có thì so `gia_tri_so` với
        `critical_low/critical_high`.

        JOIN dim_benh_nhan là INNER theo spec, nhưng dim_xet_nghiem để LEFT: một kết
        quả nguy kịch mà thiếu danh mục XN thì vẫn PHẢI hiện lên — giấu đi một ca
        nguy kịch vì lỗi danh mục là hỏng đúng thứ bảng này sinh ra để làm.

        Ngưỡng tham chiếu lấy từ chính fact (bản chụp lúc trả kết quả), KHÔNG join
        lại dim: dim đổi ngưỡng về sau thì ca cũ vẫn phải giữ ngưỡng tại thời điểm đó.
        """
        return self._q(
            f"SELECT bn.ma_benh_nhan, bn.ten_benh_nhan, "
            f"       x.ten_xn, "
            f"       f.gia_tri_text, f.gia_tri_so, f.don_vi, "
            f"       f.ref_low, f.ref_high, "
            f"       f.critical_low, f.critical_high, "
            f"       nv.ten_nhan_vien AS bs_dieu_tri, "
            # KHÔNG cast sang varchar: `CAST(timestamp AS varchar)` của Trino cho
            # ra "2026-07-28 11:15:00.000000" — dấu CÁCH, không phải ISO-8601.
            # Chuỗi đó đi thẳng ra JSON (bỏ qua `_jsonify`), FE parse hỏng và cột
            # "Giờ trả KQ" hiện dấu gạch. Để nguyên kiểu timestamp thì
            # `trino_client._jsonify` gọi .isoformat() → "2026-07-28T11:15:00",
            # đúng thứ mọi endpoint khác đang trả (xem M02 /inpatients).
            f"       {self.ts('f.t_tra_kq')} AS t_tra_kq, "
            f"       CAST(f.id_kq_xn AS varchar) AS id_kq_xn "
            f"FROM {self.t('fact_ket_qua_xn')} f "
            f"JOIN {self.t('dim_benh_nhan')} bn ON bn.ma_benh_nhan = f.ma_benh_nhan "
            # ⚠️ f.ma_xn ↔ x.ma_dv_xn — lệch tên (xem common/repository.py).
            f"LEFT JOIN {self.t('dim_xet_nghiem')} x ON x.ma_dv_xn = f.ma_xn "
            f"LEFT JOIN {self.t('dim_nhan_vien')} nv ON nv.ma_nhan_vien = f.ma_bs_dieu_tri "
            f"WHERE f.is_critical "
            f"  AND date({self.ts('f.t_tra_kq')}) = "
            f"      {self._ngay_neo('fact_ket_qua_xn')} "
            f"ORDER BY {self.ts('f.t_tra_kq')} DESC "
            f"LIMIT {limit}", None)
