"""Truy vấn /kpis/detail — drill-down của 4 card KPI."""

from ...common.repository import (
    NGAY_CHOT_DATE,
    NGUONG_CAN_DATE,
    TRANG_THAI_SQL,
    BaseKhoRepository,
)

# Bốn loại drill-down, khoá phải khớp `LOAI_*` bên service.
LOAI_TONG_MA, LOAI_HET_KHO_AV, LOAI_SAP_HET, LOAI_CAN_DATE = (
    "tong_ma", "het_kho_av", "sap_het", "can_date")

# ĐIỀU KIỆN LỌC CỦA TỪNG CARD — CHÉP ĐÚNG từ `stock_kpis/repository.py`.
#
# Đây là chỗ dễ trôi lệch nhất của mọi drill-down: card đếm một kiểu, danh sách
# lọc một kiểu, rồi card báo 6 mà bảng ra 8 dòng. Gom điều kiện thành hằng ở đây
# và dùng CHUNG một biểu thức `TRANG_THAI_SQL` với card, để sửa ngưỡng một chỗ là
# cả hai cùng đi theo.
LOC = {
    # Card 1 — quy mô danh mục ĐANG THEO DÕI: đã phân loại ABC hoặc VEN.
    LOAI_TONG_MA: "(d.ma_nhom_abc IS NOT NULL OR d.ma_nhom_ven IS NOT NULL)",
    # Card 2 — hết tồn VÀ thuộc nhóm quan trọng (giá trị cao A / sống còn V).
    LOAI_HET_KHO_AV: ("coalesce(t.ton, 0) <= 0 "
                      "AND (d.ma_nhom_abc = 'A' OR d.ma_nhom_ven = 'V')"),
    # Card 3 — dưới định mức nhưng CHƯA hết. `t.ton > 0` là phần spec bỏ sót:
    # thiếu nó thì mã hết kho bị đếm hai lần (vừa "hết" vừa "sắp hết").
    LOAI_SAP_HET: ("t.ton > 0 AND d.sl_ton_min IS NOT NULL "
                   "AND t.ton < d.sl_ton_min"),
}


class KpiDetailRepository(BaseKhoRepository):
    def _loc_them(self, loc: dict) -> str:
        """Fragment WHERE cho các bộ lọc PHỤ trong drawer.

        Luôn nối SAU điều kiện của card (`LOC[loai]`), không thay thế nó — lọc
        trong drawer là THU HẸP tập của card, không phải đổi sang tập khác. Bỏ
        điều kiện card đi thì "Hết kho A-V" lọc ABC=B sẽ ra cả mã còn hàng.

        Dùng chung cho cả câu hạt MÃ lẫn hạt LÔ vì hai câu đều alias danh mục là
        `d`. Gom một chỗ để câu đếm và câu lấy dòng không bao giờ lệch điều kiện.
        """
        dk = []
        if loc.get("abc"):
            # 'CHUA' = chưa phân loại. `= ''` không bao giờ khớp NULL trong SQL.
            dk.append("d.ma_nhom_abc IS NULL" if loc["abc"] == "CHUA"
                      else f"d.ma_nhom_abc = '{loc['abc']}'")
        if loc.get("ven"):
            dk.append("d.ma_nhom_ven IS NULL" if loc["ven"] == "CHUA"
                      else f"d.ma_nhom_ven = '{loc['ven']}'")
        if loc.get("phan_loai"):
            dk.append(f"d.phan_loai = '{loc['phan_loai']}'")
        if loc.get("tim"):
            t = loc["tim"]
            dk.append(f"(lower(d.ten_thuoc_vtyt) LIKE lower('%{t}%') "
                      f" OR lower(d.ma_thuoc_vtyt) LIKE lower('%{t}%') "
                      f" OR lower(coalesce(d.ten_hoat_chat, '')) LIKE lower('%{t}%'))")
        return "".join(f"  AND {x} " for x in dk)

    def _loc_kho_ma(self, loc: dict) -> str:
        """Lọc KHO ở hạt MÃ: phải hỏi bảng tồn vì danh mục không có cột kho."""
        if not loc.get("kho"):
            return ""
        fact = self.t("fact_ton_kho_snapshot")
        return (f"  AND d.ma_thuoc_vtyt IN (SELECT ma_thuoc_vtyt FROM {fact} "
                f"WHERE ma_kho = '{loc['kho']}' "
                f"  AND ngay_key = (SELECT max(ngay_key) FROM {fact})) ")

    def dem_ma(self, loai: str, loc: dict) -> int | None:
        """TỔNG bản ghi khớp CẢ điều kiện card LẪN bộ lọc phụ — mẫu số phân trang."""
        rows = self._q(
            f"WITH {self._cte_ton()} "
            f"SELECT CAST(count(*) AS integer) AS n "
            f"{self._tu_danh_muc()}"
            f"WHERE {LOC[loai]} {self._loc_them(loc)}{self._loc_kho_ma(loc)}", None)
        return rows[0]["n"] if rows else None

    def theo_ma(self, loai: str, loc: dict, limit: int, offset: int) -> list[dict] | None:
        """Drill-down HẠT MÃ cho 3 card đầu.

        Sắp xếp: nhóm quan trọng (A/V) lên trước, rồi tồn thấp lên trước — màn
        hình điều hành thì thứ cần xử lý phải nằm ở đầu.

        ⚠️ ORDER BY phải TẤT ĐỊNH khi có OFFSET — khoá phụ `d.ma_thuoc_vtyt` giữ
        cho một dòng không xuất hiện ở cả hai trang (hoặc rơi khỏi cả hai).
        """
        return self._q(
            f"WITH {self._cte_ton()} "
            f"SELECT {self.COT_MAT_HANG}, d.ten_hoat_chat, d.ham_luong, d.phan_loai "
            f"{self._tu_danh_muc()}"
            f"WHERE {LOC[loai]} {self._loc_them(loc)}{self._loc_kho_ma(loc)}"
            f"ORDER BY CASE WHEN d.ma_nhom_abc = 'A' OR d.ma_nhom_ven = 'V' THEN 0 ELSE 1 END, "
            f"         coalesce(t.ton, 0), d.ten_thuoc_vtyt, d.ma_thuoc_vtyt "
            f"OFFSET {offset} LIMIT {limit}", None)

    def _dieu_kien_lo(self, loc: dict) -> str:
        """WHERE của hạt LÔ: điều kiện cận date + bộ lọc phụ. `kho` lọc THẲNG
        trên dòng tồn (khác hạt mã — ở đây mỗi dòng đã thuộc đúng một kho)."""
        kho = f"  AND f.ma_kho = '{loc['kho']}' " if loc.get("kho") else ""
        return (f"WHERE f.ngay_key = chot.k "
                f"  AND f.sl_ton_kho > 0 "
                f"  AND f.han_su_dung IS NOT NULL "
                f"  AND date_diff('day', {NGAY_CHOT_DATE}, f.han_su_dung) "
                f"      BETWEEN 0 AND {NGUONG_CAN_DATE} "
                f"{kho}{self._loc_them(loc)}")

    def dem_lo(self, loc: dict) -> int | None:
        fact = self.t("fact_ton_kho_snapshot")
        rows = self._q(
            f"WITH chot AS (SELECT max(ngay_key) AS k FROM {fact}) "
            f"SELECT CAST(count(*) AS integer) AS n "
            f"FROM {fact} f CROSS JOIN chot "
            f"LEFT JOIN {self.t('dim_thuoc_vtyt')} d ON d.ma_thuoc_vtyt = f.ma_thuoc_vtyt "
            f"{self._dieu_kien_lo(loc)}", None)
        return rows[0]["n"] if rows else None

    def theo_lo(self, loc: dict, limit: int, offset: int) -> list[dict] | None:
        """Drill-down card 4 — HẠT LÔ, khác hẳn 3 card kia.

        Card "Sắp hết hạn 30 ngày" đếm LÔ chứ không đếm mã, nên danh sách của nó
        cũng phải là lô: cùng một mặt hàng có thể có lô cận date và lô hạn còn
        dài, gộp về mã thì mất đúng thông tin cần để xuất hàng.

        `sl_ton_kho > 0`: lô đã hết thì hạn của nó không còn là việc phải xử lý.
        `>= 0`: lô ĐÃ QUÁ HẠN không nằm ở đây — đó là việc huỷ hàng, khác hẳn
        việc giục xuất trước, và card cũng cố ý không đếm chúng.

        Sắp theo hạn TĂNG DẦN = đúng thứ tự phải xuất (FEFO).
        """
        fact = self.t("fact_ton_kho_snapshot")
        return self._q(
            f"WITH chot AS (SELECT max(ngay_key) AS k FROM {fact}) "
            f"SELECT f.ma_thuoc_vtyt, d.ten_thuoc_vtyt, d.don_vi_tinh, "
            f"       d.ma_nhom_abc, d.ma_nhom_ven, "
            f"       f.so_lo, f.ma_kho, k.ten_kho, f.sl_ton_kho, f.han_su_dung, "
            f"       date_diff('day', {NGAY_CHOT_DATE}, f.han_su_dung) AS so_ngay_con_han "
            f"FROM {fact} f "
            f"CROSS JOIN chot "
            f"LEFT JOIN {self.t('dim_thuoc_vtyt')} d ON d.ma_thuoc_vtyt = f.ma_thuoc_vtyt "
            f"LEFT JOIN {self.t('dim_kho')} k ON k.ma_kho = f.ma_kho "
            f"{self._dieu_kien_lo(loc)}"
            f"ORDER BY f.han_su_dung, d.ten_thuoc_vtyt, f.so_lo, f.ma_kho "
            f"OFFSET {offset} LIMIT {limit}", None)
