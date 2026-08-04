"""Truy vấn /lab/kpis — số thật từ silver luồng ingest."""

from ...common.repository import BaseClsRepository


class LabKpisRepository(BaseClsRepository):
    def mau_dang_xu_ly(self) -> list[dict] | None:
        """Số mẫu ĐANG XỬ LÝ, tách theo nhóm XN. Một câu cho cả 4 con số của spec
        (tổng + HH + SH + VS) — 4 câu riêng vừa tốn 4 vòng Trino vừa có thể lệch
        nhau nếu dữ liệu đổi giữa chừng.

        "Đang xử lý" = đã lấy mẫu nhưng CHƯA trả kết quả (spec: `t_lay_mau IS NOT
        NULL AND t_tra_kq IS NULL`).

        LỌC THEO NGÀY NEO (đổi 31/07/2026 theo yêu cầu chủ dự án). Trước đó câu này
        KHÔNG lọc ngày, nên thẻ hiện TOÀN BỘ hàng tồn của mọi ngày (42) trong khi
        drawer mở ra lại chỉ liệt kê một ngày — hai con số cạnh nhau nói hai phạm vi
        mà không nhãn nào nói ra. Nay đảo lại cho đúng cách đọc tự nhiên:

            THẺ    = mẫu CỦA NGÀY HÔM NAY còn đang xử lý   (phạm vi hẹp)
            DRAWER = tổng tồn của MỌI NGÀY                  (phạm vi rộng)

        Không mất thông tin: phần tồn của các ngày trước vẫn nằm nguyên trong
        drawer (`tong_dang_xu_ly`), tức là bấm vào thẻ là thấy — chứ không bị giấu
        như khi lọc ngày ở CẢ hai nơi.

        ⚠️ HỆ QUẢ PHẢI BIẾT: ngày nào phòng XN chưa chỉ định ca nào thì thẻ ra 0
        dù kho vẫn còn mẫu tồn từ hôm trước. Đó là số ĐÚNG theo định nghĩa mới, và
        `trend` luôn kèm ngày neo để 0 đọc được là "hôm nay chưa có", không phải
        "hệ thống hỏng". Muốn nhìn hàng tồn tích luỹ thì mở drawer.

        Lọc theo `t_chi_dinh` (ngày VẬN HÀNH) chứ không theo `t_lay_mau`: đó là cột
        định nghĩa "hôm nay" cho cả module (xem `_ngay_neo`) và cũng là cột mà bộ
        lọc ngày của drawer dùng — hai nơi lọc hai cột khác nhau thì thẻ và drawer
        lại lệch lần nữa.

        LEFT JOIN chứ không JOIN: mẫu có mã XN không nằm trong danh mục vẫn phải
        được ĐẾM vào tổng (gom vào nhóm 'Khác'), nếu không thì tổng của dashboard
        nhỏ hơn số mẫu thật mà không ai biết vì sao.
        """
        return self._q(
            f"SELECT coalesce(n.ten_nhom_xn, 'Khác') AS nhom, "
            f"       CAST(count(*) AS integer) AS so_mau "
            f"FROM {self.t('fact_ket_qua_xn')} f "
            # ⚠️ f.ma_xn ↔ x.ma_dv_xn — lệch tên (xem common/repository.py).
            f"LEFT JOIN {self.t('dim_xet_nghiem')} x ON x.ma_dv_xn = f.ma_xn "
            f"LEFT JOIN {self.t('dim_nhom_xn')} n ON n.ma_nhom_xn = x.ma_nhom_xn "
            # "Đang xử lý" = đã lấy mẫu THẬT và chưa trả kết quả THẬT — xem
            # `da_xay_ra`/`chua_xay_ra`. Mốc trả kết quả ở tương lai mà đọc bằng
            # `IS NULL` thì mẫu bị coi như đã xong và biến mất khỏi card này.
            f"WHERE {self.da_xay_ra('f.t_lay_mau')} AND {self.chua_xay_ra('f.t_tra_kq')} "
            f"  AND date({self.ts('f.t_chi_dinh')}) = {self._ngay_neo('fact_ket_qua_xn')} "
            f"GROUP BY coalesce(n.ten_nhom_xn, 'Khác') "
            f"ORDER BY count(*) DESC", None)

    def tong_moi_ngay(self) -> int | None:
        """Tổng mẫu đang xử lý của MỌI NGÀY — để `trend` của thẻ nói được phần tồn
        đang nằm trong drawer.

        Nếu không có con số này thì thẻ ghi 0 vào hôm chưa có chỉ định, và không có
        gì gợi ý rằng bấm vào sẽ thấy 42 mẫu tồn — người dùng sẽ không bấm.
        """
        rows = self._q(
            f"SELECT CAST(count(*) AS integer) AS n "
            f"FROM {self.t('fact_ket_qua_xn')} f "
            f"WHERE {self.da_xay_ra('f.t_lay_mau')} "
            f"  AND {self.chua_xay_ra('f.t_tra_kq')}", None)
        return rows[0]["n"] if rows else None
