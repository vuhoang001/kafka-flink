"""Truy vấn /inventory/{ma_thuoc_vtyt} — chi tiết một mặt hàng."""

from ...common.repository import NGAY_CHOT_DATE, BaseKhoRepository


class StockDetailRepository(BaseKhoRepository):
    def mat_hang(self, ma: str) -> list[dict] | None:
        """Toàn bộ thuộc tính danh mục + tồn gộp. `ma` đã qua `gold.safe_str`.

        ⚠️ TRẢ VỀ LIST, KHÔNG PHẢI DICT — cố ý. Rút sẵn `rows[0] if rows else None`
        ở đây thì `None` mang HAI nghĩa gộp làm một: "Trino hỏng" và "mã không tồn
        tại". Service không tách được hai thứ đó nên phải chọn bừa một mã HTTP, và
        lần chạy thật đã cho ra đúng lỗi đó: `/inventory/KHONG_CO` trả **503** thay
        vì 404, tức là lúc kho dữ liệu hỏng thật thì màn hình lại báo "không có mặt
        hàng này" — chỉ sai hướng điều tra.

        Quy ước ở đây khớp `_q`:
            None  → không đọc được   → 503
            []    → đọc được, không có mã đó → 404
            [row] → tìm thấy

        Trả về CẢ 4 cột đấu thầu — đây là chỗ DUY NHẤT trong module đọc tới chúng.
        Bảng danh sách cố tình không có (7 cột đã kín màn hình), nhưng khi đã mở
        một mặt hàng ra xem thì số quyết định thầu và đơn giá là thứ người đặt
        hàng cần ngay, không nên bắt họ mở phần mềm khác.
        """
        return self._q(
            f"WITH {self._cte_ton()} "
            f"SELECT {self.COT_MAT_HANG}, "
            f"       d.ten_hoat_chat, d.ham_luong, d.ma_duong_dung, d.duong_dung, "
            f"       d.so_dang_ky, d.ma_nhom_byt, d.phan_loai, "
            f"       d.co_dau_thau, d.so_qd_thau, d.so_luong_thau, d.don_gia_thau "
            f"{self._tu_danh_muc()}"
            f"WHERE d.ma_thuoc_vtyt = '{ma}'", None)

    def cac_lo(self, ma: str) -> list[dict] | None:
        """Từng lô × kho của mặt hàng tại ngày chốt — phần mà bảng gộp giấu đi.

        SẮP THEO HẠN TĂNG DẦN: đây chính là thứ tự FEFO, tức thứ tự phải xuất kho.
        Lô đã hết (`sl_ton_kho <= 0`) VẪN TRẢ VỀ nhưng xuống cuối: thủ kho cần
        thấy lô vừa cạn để đối chiếu, chỉ là nó không còn phải xuất nữa.

        `ten_kho` lấy qua LEFT JOIN, không phải JOIN: kho bị xoá khỏi danh mục thì
        dòng tồn vẫn phải hiện ra — mất tên kho còn hơn mất cả số lượng.
        """
        fact = self.t("fact_ton_kho_snapshot")
        return self._q(
            f"WITH chot AS (SELECT max(ngay_key) AS k FROM {fact}) "
            f"SELECT f.so_lo, f.ma_kho, k.ten_kho, "
            f"       f.sl_ton_kho, f.han_su_dung, "
            f"       date_diff('day', {NGAY_CHOT_DATE}, f.han_su_dung) AS so_ngay_con_han "
            f"FROM {fact} f "
            f"CROSS JOIN chot "
            f"LEFT JOIN {self.t('dim_kho')} k ON k.ma_kho = f.ma_kho "
            f"WHERE f.ngay_key = chot.k AND f.ma_thuoc_vtyt = '{ma}' "
            f"ORDER BY CASE WHEN f.sl_ton_kho > 0 THEN 0 ELSE 1 END, "
            f"         f.han_su_dung, f.so_lo", None)

    def mo_ta_phan_nhom(self, ma_abc: str | None, ma_ven: str | None) -> dict:
        """Mô tả nghĩa của nhóm ABC / VEN — lý do hai bảng phân nhóm tồn tại.

        Không hard-code mô tả trong service: bệnh viện sửa định nghĩa nhóm (đổi
        ngưỡng giá trị của A/B/C) thì sửa ở danh mục, không phải build lại image.
        Hai câu riêng vì mã có thể NULL — join chung một câu thì mặt hàng chưa
        phân loại làm rỗng cả hai vế.
        """
        out: dict[str, str | None] = {"mo_ta_abc": None, "mo_ta_ven": None}
        if ma_abc:
            r = self._q(f"SELECT mo_ta_nhom_abc AS m FROM {self.t('dim_phan_nhom_abc')} "
                        f"WHERE ma_nhom_abc = '{ma_abc}'", None)
            out["mo_ta_abc"] = r[0]["m"] if r else None
        if ma_ven:
            r = self._q(f"SELECT mo_ta_nhom_ven AS m FROM {self.t('dim_phan_nhom_ven')} "
                        f"WHERE ma_nhom_ven = '{ma_ven}'", None)
            out["mo_ta_ven"] = r[0]["m"] if r else None
        return out
