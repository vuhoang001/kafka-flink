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

    def _dieu_kien(self, ngay: str | None, khoa: str | None) -> str:
        dk = [f"f.kq_ra_soat <> '{KQ_OK}'"]
        if ngay:
            dk.append(f"date({self.ts('f.time_doi_soat')}) = DATE '{ngay}'")
        if khoa:
            dk.append(f"f.ma_phong_ban = '{khoa}'")
        return f"WHERE {' AND '.join(dk)} "

    def danh_sach(self, ngay, khoa, limit: int, offset: int) -> list[dict] | None:
        """Một TRANG. Sắp theo SỐ TIỀN RỦI RO GIẢM DẦN — hồ sơ mất nhiều tiền nhất
        phải nằm ở trang đầu. Sắp theo thời gian thì một hồ sơ 3,8 triệu bị đẩy
        xuống dưới chục hồ sơ vài trăm nghìn quét sau nó."""
        return self._q(
            f"{self.ho_so_select()}"
            f"{self.ho_so_tu_dau(self._dieu_kien(ngay, khoa))}"
            f"ORDER BY f.so_tien_rui_ro DESC NULLS LAST, f.ma_ho_so "
            f"OFFSET {offset} LIMIT {limit}", None)

    def tong_hop(self, ngay, khoa) -> dict | None:
        """Tổng dòng + tổng tiền rủi ro, cộng trên CÙNG bộ lọc với danh sách.

        Lọc một khoa mà cảnh báo tổng vẫn là của toàn viện thì người dùng đi tìm
        những dòng không có trong bảng.
        """
        rows = self._q(
            f"SELECT CAST(count(*) AS integer) AS tong, "
            f"       coalesce(sum(f.so_tien_rui_ro), 0) AS tong_rui_ro, "
            f"       CAST(count(DISTINCT f.ma_phong_ban) AS integer) AS so_khoa "
            f"{self.ho_so_tu_dau(self._dieu_kien(ngay, khoa))}", None)
        return rows[0] if rows else None
