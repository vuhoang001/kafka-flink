"""Truy vấn /billing-alerts — danh sách cảnh báo sai lệch chỉ định/thanh toán."""

from ...common.repository import KQ_OK, BaseTaiChinhRepository


class BillingAlertsRepository(BaseTaiChinhRepository):
    """Hồ sơ có LỖI RPA, neo theo NGÀY ĐỐI SOÁT.

    `kq_ra_soat <> 'OK'` là điều kiện cốt lõi, không phải bộ lọc tuỳ chọn: hồ sơ
    sạch vẫn còn giá trị cũ ở `so_tien_rui_ro` (bẫy #7), bỏ điều kiện là bảng báo
    động cho những hồ sơ đã sửa xong.
    """

    # `ngay_doi_soat_moi()` nằm ở BASE, dùng chung với card "Sai lệch RPA phát
    # hiện" của `/kpis` — hai bên phải neo cùng một ngày, xem docstring hàm đó.

    # Bốn cột được ô tìm kiếm quét. Hai cột đầu nằm ở bảng dim đã join sẵn trong
    # `ho_so_tu_dau()` — tìm theo TÊN bệnh nhân/khoa là cách người dùng thật sự
    # gõ, tìm theo mã thì phải nhớ 'PB006' mới ra được khoa Khám bệnh.
    COT_TIM = ("f.ma_ho_so", "b.ten_benh_nhan", "p.ten_phong_ban", "f.loi_rpa")

    def _dieu_kien(self, ngay: str | None, khoa: str | None, q: str | None = None) -> str:
        dk = [f"f.kq_ra_soat <> '{KQ_OK}'"]
        if ngay:
            dk.append(f"date({self.ts('f.time_doi_soat')}) = DATE '{ngay}'")
        if khoa:
            dk.append(f"f.ma_phong_ban = '{khoa}'")
        if q:
            # `lower(...) LIKE '%…%'` chứ không `contains`: cột nào NULL thì phép so
            # ra NULL (không phải false) và dòng rụng khỏi kết quả — hồ sơ chưa có
            # `loi_rpa` là dòng đáng nhìn nhất mà lại biến mất. `coalesce` chặn đúng
            # chỗ đó. `q` đã đi qua `safe_str` ở service (nháy đơn đã nhân đôi).
            ve = " OR ".join(
                f"lower(coalesce({c}, '')) LIKE '%{q.lower()}%'" for c in self.COT_TIM)
            dk.append(f"({ve})")
        return f"WHERE {' AND '.join(dk)} "

    def danh_sach(self, ngay, khoa, limit: int, offset: int, q=None) -> list[dict] | None:
        """Một TRANG — CẮT Ở DATABASE, không cắt mảng ở client.

        `OFFSET … LIMIT …` nằm trong chính câu SQL nên mỗi lần lật trang chỉ có
        `limit` dòng đi qua Trino và qua dây. Kéo cả bảng về rồi cắt ở front-end
        thì mỗi lần bấm trang vẫn phải chờ toàn bộ hồ sơ của ngày đối soát.

        Sắp theo SỐ TIỀN RỦI RO GIẢM DẦN — hồ sơ mất nhiều tiền nhất phải nằm ở
        trang đầu. Sắp theo thời gian thì một hồ sơ 3,8 triệu bị đẩy xuống dưới
        chục hồ sơ vài trăm nghìn quét sau nó.

        Chốt thứ tự bằng `f.ma_ho_so` ở vế sau: hai hồ sơ CÙNG số tiền mà không có
        khoá phụ thì Trino tự do đổi thứ tự giữa hai lần chạy, và cùng một dòng có
        thể hiện ở cả trang 1 lẫn trang 2 (hoặc không hiện ở đâu cả).
        """
        return self._q(
            f"{self.ho_so_select()}"
            f"{self.ho_so_tu_dau(self._dieu_kien(ngay, khoa, q))}"
            f"ORDER BY f.so_tien_rui_ro DESC NULLS LAST, f.ma_ho_so "
            f"OFFSET {offset} LIMIT {limit}", None)

    def tong_hop(self, ngay, khoa, q=None) -> dict | None:
        """Tổng dòng + tổng tiền rủi ro, cộng trên CÙNG bộ lọc với danh sách.

        Lọc một khoa mà cảnh báo tổng vẫn là của toàn viện thì người dùng đi tìm
        những dòng không có trong bảng.

        `tong` ở đây LÀ MẪU SỐ CỦA PHÂN TRANG — đếm trên toàn bộ tập khớp bộ lọc,
        KHÔNG phải độ dài trang. Thiếu nó thì thanh phân trang chỉ hiện đúng 1
        trang dù kho còn hàng chục dòng.
        """
        rows = self._q(
            f"SELECT CAST(count(*) AS integer) AS tong, "
            f"       coalesce(sum(f.so_tien_rui_ro), 0) AS tong_rui_ro, "
            f"       CAST(count(DISTINCT f.ma_phong_ban) AS integer) AS so_khoa "
            f"{self.ho_so_tu_dau(self._dieu_kien(ngay, khoa, q))}", None)
        return rows[0] if rows else None

    def ngay_co_loi(self, limit: int = 60) -> list[dict] | None:
        """Các NGÀY ĐỐI SOÁT có ít nhất một hồ sơ lỗi — options của ô lọc thời gian.

        DANH SÁCH RỜI RẠC, KHÔNG PHẢI Ô LỊCH: RPA quét theo mẻ và cũng quét những
        ngày sạch bong, nên phần lớn ngày trong tháng không có gì để xem. Cho một
        cái lịch thì người dùng bấm trúng ngày sạch, ra bảng rỗng, rồi không biết
        hôm đó RPA chưa chạy hay chạy mà không thấy lỗi. Một danh sách "27/07 (3 hồ
        sơ)" trả lời sẵn cả hai câu.

        Cùng điều kiện `kq_ra_soat <> 'OK'` với `ngay_doi_soat_moi()` ở base, nên
        phần tử ĐẦU của danh sách này chính là ngày mặc định của card.

        Chặn `limit` vì đây là options của một dropdown, không phải dữ liệu: RPA
        chạy hằng ngày thì 60 mục đã là hai tháng, dài hơn nữa thì cuộn không nổi.
        """
        return self._q(
            f"SELECT CAST(date({self.ts('f.time_doi_soat')}) AS varchar) AS ngay, "
            f"       CAST(count(*) AS integer) AS so_ho_so "
            f"FROM {self.t('fact_ra_soat_ho_so_bhyt')} f "
            f"WHERE f.kq_ra_soat <> '{KQ_OK}' "
            f"  AND f.time_doi_soat IS NOT NULL "
            f"GROUP BY date({self.ts('f.time_doi_soat')}) "
            f"ORDER BY 1 DESC LIMIT {int(limit)}", None)

    def khoa_co_canh_bao(self, ngay: str | None) -> list[dict] | None:
        """Danh sách khoa CÓ cảnh báo trong ngày đối soát — options của ô lọc khoa.

        Rút từ chính tập dữ liệu, KHÔNG lấy `dim_phong_ban` đầy đủ: dropdown liệt
        kê 7 khoa mà 5 khoa chọn vào ra bảng rỗng thì người dùng tưởng bộ lọc hỏng.

        KHÔNG lệ thuộc bộ lọc khoa/tìm kiếm đang bật — nếu không, chọn một khoa
        xong thì dropdown chỉ còn đúng khoa đó và không còn đường quay lại.
        """
        return self._q(
            f"SELECT f.ma_phong_ban, "
            f"       coalesce(p.ten_phong_ban, f.ma_phong_ban) AS ten_phong_ban, "
            f"       CAST(count(*) AS integer) AS so_ho_so "
            f"{self.ho_so_tu_dau(self._dieu_kien(ngay, None))}"
            f"GROUP BY f.ma_phong_ban, p.ten_phong_ban "
            f"ORDER BY 2", None)
