"""Truy vấn /inventory — bảng danh sách tồn kho."""

from ...common.repository import TRANG_THAI_SQL, BaseKhoRepository


class StockListRepository(BaseKhoRepository):
    def _dieu_kien(self, loc: dict) -> str:
        """Fragment WHERE dựng từ bộ lọc. Mọi giá trị ĐÃ qua `gold.safe_str` ở service.

        Gom vào MỘT hàm để câu đếm và câu lấy dòng luôn dùng CÙNG điều kiện — hai
        chỗ viết tay hai lần là kiểu lỗi mà phân trang phơi ra ngay: tổng báo 40
        nhưng lật hết trang chỉ ra 31 dòng.
        """
        dk = []
        if loc.get("trang_thai"):
            dk.append(f"{TRANG_THAI_SQL} = '{loc['trang_thai']}'")
        if loc.get("abc"):
            # 'CHUA' = chưa phân loại. Không dùng chuỗi rỗng làm giá trị lọc:
            # `= ''` không bao giờ khớp NULL trong SQL.
            dk.append("d.ma_nhom_abc IS NULL" if loc["abc"] == "CHUA"
                      else f"d.ma_nhom_abc = '{loc['abc']}'")
        if loc.get("ven"):
            dk.append("d.ma_nhom_ven IS NULL" if loc["ven"] == "CHUA"
                      else f"d.ma_nhom_ven = '{loc['ven']}'")
        if loc.get("phan_loai"):
            dk.append(f"d.phan_loai = '{loc['phan_loai']}'")
        if loc.get("kho"):
            # Lọc theo KHO phải hỏi bảng tồn, không hỏi danh mục: một mặt hàng
            # nằm ở nhiều kho, và `dim_thuoc_vtyt` không có cột kho.
            fact = self.t("fact_ton_kho_snapshot")
            dk.append(
                f"d.ma_thuoc_vtyt IN (SELECT ma_thuoc_vtyt FROM {fact} "
                f"WHERE ma_kho = '{loc['kho']}' "
                f"  AND ngay_key = (SELECT max(ngay_key) FROM {fact}))")
        if loc.get("tim"):
            t = loc["tim"]
            dk.append(f"(lower(d.ten_thuoc_vtyt) LIKE lower('%{t}%') "
                      f" OR lower(d.ma_thuoc_vtyt) LIKE lower('%{t}%') "
                      f" OR lower(coalesce(d.ten_hoat_chat, '')) LIKE lower('%{t}%'))")
        return f"WHERE {' AND '.join(dk)} " if dk else ""

    def danh_sach(self, loc: dict, limit: int, offset: int) -> list[dict] | None:
        """Một TRANG của danh sách, đã lọc.

        SẮP XẾP CÓ CHỦ Ý: hết kho lên đầu, rồi sắp hết, rồi đủ; trong cùng trạng
        thái thì nhóm quan trọng (A/V) lên trước. Màn hình này để ĐIỀU HÀNH — thứ
        cần xử lý phải nằm ở trang đầu.

        ⚠️ ORDER BY phải TẤT ĐỊNH khi có OFFSET. Thiếu khoá phụ `d.ma_thuoc_vtyt`
        thì hai mặt hàng cùng trạng thái + cùng tên có thứ tự tuỳ engine, và một
        dòng có thể xuất hiện ở cả trang 1 lẫn trang 2 (hoặc biến mất khỏi cả hai).
        """
        return self._q(
            f"WITH {self._cte_ton()} "
            f"SELECT {self.COT_MAT_HANG}, d.ten_hoat_chat, d.ham_luong, d.phan_loai "
            f"{self._tu_danh_muc()}"
            f"{self._dieu_kien(loc)}"
            f"ORDER BY CASE {TRANG_THAI_SQL} WHEN 'OUT' THEN 0 WHEN 'LOW' THEN 1 ELSE 2 END, "
            f"         CASE WHEN d.ma_nhom_abc = 'A' OR d.ma_nhom_ven = 'V' THEN 0 ELSE 1 END, "
            f"         d.ten_thuoc_vtyt, d.ma_thuoc_vtyt "
            f"OFFSET {offset} LIMIT {limit}", None)

    def dem_loc(self, loc: dict) -> int | None:
        """TỔNG số bản ghi KHỚP BỘ LỌC — mẫu số của phân trang.

        Khác `dem_theo_trang_thai` (đếm trên TOÀN danh mục cho 4 chip): số này đi
        theo bộ lọc đang bật, để giao diện ghi đúng "Tổng 12 mã" thay vì 50.
        """
        rows = self._q(
            f"WITH {self._cte_ton()} "
            f"SELECT CAST(count(*) AS integer) AS n "
            f"{self._tu_danh_muc()}"
            f"{self._dieu_kien(loc)}", None)
        return rows[0]["n"] if rows else None

    def dem_theo_trang_thai(self) -> dict | None:
        """4 chip lọc. Đếm trên TOÀN danh mục, KHÔNG chịu ảnh hưởng bộ lọc đang bật.

        Đây là điểm dễ sai nhất của bộ chip: nếu đếm sau khi đã lọc thì bấm "Hết
        kho" xong ba chip kia đều về 0, và người dùng mất luôn đường quay lại.
        """
        rows = self._q(
            f"WITH {self._cte_ton()} "
            f"SELECT CAST(count(*) AS integer) AS tat_ca, "
            f"       CAST(count_if({TRANG_THAI_SQL} = 'OUT') AS integer) AS het_kho, "
            f"       CAST(count_if({TRANG_THAI_SQL} = 'LOW') AS integer) AS sap_het, "
            f"       CAST(count_if({TRANG_THAI_SQL} = 'OK') AS integer) AS du "
            f"{self._tu_danh_muc()}", None)
        return rows[0] if rows else None

    def bo_loc_co_san(self) -> dict:
        """Giá trị có thật để dựng dropdown — không hard-code ở front-end.

        Danh mục đổi (thêm kho, thêm phân loại) thì dropdown đi theo, không phải
        sửa code FE. Trả rỗng khi không đọc được, FE tự ẩn bộ lọc đó.
        """
        pl = self._q(f"SELECT DISTINCT phan_loai FROM {self.t('dim_thuoc_vtyt')} "
                     f"WHERE phan_loai IS NOT NULL ORDER BY 1", None)
        kho = self._q(f"SELECT ma_kho, ten_kho FROM {self.t('dim_kho')} ORDER BY ma_kho", None)
        return {
            "phan_loai": [r["phan_loai"] for r in pl] if pl else [],
            "kho": [{"ma_kho": r["ma_kho"], "ten_kho": r["ten_kho"]} for r in kho] if kho else [],
        }
