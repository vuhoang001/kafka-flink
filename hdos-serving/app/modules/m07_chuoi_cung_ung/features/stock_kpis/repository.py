"""Truy vấn /kpis — số thật từ silver luồng ingest."""

from ...common.repository import NGAY_CHOT_DATE, NGUONG_CAN_DATE, BaseKhoRepository


class StockKpisRepository(BaseKhoRepository):
    def tong_hop_danh_muc(self) -> dict | None:
        """3 card đầu + số liệu 3 chip lọc, trong MỘT câu.

        Gộp một câu vì cả 5 con số đều đọc CÙNG một phép gộp tồn theo mã: tách ra
        5 câu là 5 lần quét bảng, và tệ hơn — mỗi câu có thể trôi khác nhau khi ai
        đó sửa ngưỡng ở một chỗ mà quên bốn chỗ kia.

        `tong_ma` (card 1) đếm mã ĐÃ PHÂN LOẠI ABC hoặc VEN, đúng theo spec.
        `tong_danh_muc` đếm TẤT CẢ — chip "Tất cả" dùng số này. Hai số bằng nhau
        khi mọi mã đều đã phân loại, nhưng KHÔNG được coi là một: mã chưa phân
        loại vẫn phải nằm trong bảng để còn phân loại được.
        """
        rows = self._q(
            f"WITH {self._cte_ton()} "
            f"SELECT "
            # Card 1 — quy mô danh mục đang theo dõi.
            f"  CAST(count_if(d.ma_nhom_abc IS NOT NULL OR d.ma_nhom_ven IS NOT NULL) "
            f"       AS integer) AS tong_ma, "
            # Card 2 — hết kho VÀ thuộc nhóm quan trọng (giá trị cao A / sống còn V).
            f"  CAST(count_if(coalesce(t.ton, 0) <= 0 "
            f"                AND (d.ma_nhom_abc = 'A' OR d.ma_nhom_ven = 'V')) "
            f"       AS integer) AS het_kho_av, "
            # Card 3 — dưới định mức nhưng CHƯA hết. `t.ton > 0` là phần spec bỏ
            # sót: thiếu nó thì mã hết kho bị đếm hai lần (vừa "hết" vừa "sắp
            # hết") và 3 chip cộng lại vượt quá tổng danh mục.
            f"  CAST(count_if(t.ton > 0 AND d.sl_ton_min IS NOT NULL "
            f"                AND t.ton < d.sl_ton_min) AS integer) AS sap_het, "
            f"  CAST(count_if(coalesce(t.ton, 0) <= 0) AS integer) AS het_kho, "
            f"  CAST(count(*) AS integer) AS tong_danh_muc "
            f"{self._tu_danh_muc()}", None)
        return rows[0] if rows else None

    def lo_can_date(self) -> int | None:
        """Card 4 — số LÔ còn tồn có hạn dùng trong `NGUONG_CAN_DATE` ngày tới.

        ĐẾM DÒNG, không `count(DISTINCT so_lo)` như spec viết: số lô là mã của nhà
        sản xuất, hai mặt hàng khác nhau hoàn toàn có thể trùng số lô ('L240701').
        Đếm distinct theo mình `so_lo` thì hai lô khác nhau gộp thành một và con số
        tụt xuống — mà tụt bao nhiêu thì phụ thuộc dữ liệu, không ai phát hiện ra.
        Grain của bảng đã là (ngày × kho × mã × lô) nên mỗi dòng ĐÃ LÀ một lô.

        `sl_ton_kho > 0`: lô đã hết thì hạn của nó không còn là việc phải xử lý.
        `>= 0`: lô ĐÃ QUÁ HẠN không tính vào card này — đó là việc huỷ hàng, khác
        hẳn việc giục xuất trước; gộp chung thì con số "cần ưu tiên xuất" sai.
        """
        fact = self.t("fact_ton_kho_snapshot")
        rows = self._q(
            f"WITH chot AS (SELECT max(ngay_key) AS k FROM {fact}) "
            f"SELECT CAST(count(*) AS integer) AS so_lo "
            f"FROM {fact} f CROSS JOIN chot "
            f"WHERE f.ngay_key = chot.k "
            f"  AND f.sl_ton_kho > 0 "
            f"  AND f.han_su_dung IS NOT NULL "
            f"  AND date_diff('day', {NGAY_CHOT_DATE}, f.han_su_dung) "
            f"      BETWEEN 0 AND {NGUONG_CAN_DATE}", None)
        return rows[0]["so_lo"] if rows else None
