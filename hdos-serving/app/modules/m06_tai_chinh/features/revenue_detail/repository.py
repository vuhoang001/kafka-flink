"""Truy vấn /revenue/detail — drill-down phiếu thu, mở ra từ 2 card doanh thu."""

from ...common.repository import DOANH_THU_SQL, BaseTaiChinhRepository


class RevenueDetailRepository(BaseTaiChinhRepository):
    """Danh sách DÒNG PHIẾU THU, phân trang.

    Grain của bảng là DÒNG DỊCH VỤ, không phải phiếu: một phiếu thu nhiều dịch vụ
    ra nhiều dòng, cùng `so_phieu`. Đó là hình dạng đúng để cộng tiền, nhưng phải
    nói ra trên giao diện — người dùng đếm dòng rồi bảo "hôm nay thu 85 phiếu"
    trong khi thực tế là 85 dòng của ít phiếu hơn nhiều.
    """

    def _tu_dau(self, dk: str) -> str:
        return (
            f"FROM {self.t('fact_thu_ngan')} f "
            f"LEFT JOIN {self.t('dim_benh_nhan')} b ON b.ma_benh_nhan = f.ma_benh_nhan "
            f"LEFT JOIN {self.t('dim_phong_ban')} p ON p.ma_phong_ban = f.ma_phong_ban "
            f"LEFT JOIN {self.t('dim_dich_vu_vien_phi')} d ON d.ma_dich_vu = f.ma_dich_vu "
            f"LEFT JOIN {self.t('dim_doi_tuong_thanh_toan')} t "
            f"       ON t.doi_tuong_key = f.doi_tuong_key "
            f"{dk}"
        )

    def _dieu_kien(self, tu: int, den: int, doi_tuong: int | None,
                   khoa: str | None, loai_phieu: str | None,
                   chi_doanh_thu: bool) -> str:
        """Fragment WHERE dùng CHUNG cho câu lấy dòng và câu đếm/cộng.

        Hai câu dùng chung một fragment là bắt buộc: bảng lọc một tập mà dải tổng
        hợp phía trên cộng một tập khác thì không ai phát hiện ra cho tới lúc đem
        đi đối chiếu.
        """
        dk = [f"f.date_key BETWEEN {tu} AND {den}"]
        if chi_doanh_thu:
            dk.append(DOANH_THU_SQL)
        if doi_tuong is not None:
            dk.append(f"f.doi_tuong_key = {doi_tuong}")
        if khoa:
            dk.append(f"f.ma_phong_ban = '{khoa}'")
        if loai_phieu:
            dk.append(f"f.loai_phieu = '{loai_phieu}'")
        return f"WHERE {' AND '.join(dk)} "

    def danh_sach(self, tu, den, doi_tuong, khoa, loai_phieu, chi_doanh_thu,
                  limit: int, offset: int) -> list[dict] | None:
        """Một TRANG. Sắp: mới nhất trước, rồi theo số phiếu để các dòng CÙNG MỘT
        PHIẾU đứng liền nhau — người đối chiếu cầm tờ phiếu giấy trên tay."""
        return self._q(
            f"SELECT f.id_thu_ngan, f.so_phieu, f.loai_phieu, f.la_doanh_thu, "
            f"       f.date_key, CAST(f.time_key AS integer) AS time_key, "
            f"       f.ma_benh_nhan, b.ten_benh_nhan, "
            f"       f.ma_phong_ban, coalesce(p.ten_phong_ban, f.ma_phong_ban) AS ten_phong_ban, "
            f"       f.ma_dich_vu, d.ten_dich_vu, d.loai_dich_vu, "
            f"       CAST(f.doi_tuong_key AS integer) AS doi_tuong_key, t.ten_doi_tuong, "
            f"       f.luot_dieu_tri_id, "
            # `bh_tu_tra` tách khỏi `bhyt_tra` 03/08/2026 (quỹ BHYT ≠ BH tư nhân).
            # Đi qua `cot_bh_tu()` vì cột có thể CHƯA TỒN TẠI — xem docstring ở đó.
            f"       f.thanh_tien, f.bhyt_tra, {self.cot_bh_tu()} AS bh_tu_tra, "
            f"       f.bn_tra, f.bncct, f.bntt "
            f"{self._tu_dau(self._dieu_kien(tu, den, doi_tuong, khoa, loai_phieu, chi_doanh_thu))}"
            f"ORDER BY f.date_key DESC, f.time_key DESC, f.so_phieu, f.id_thu_ngan "
            f"OFFSET {offset} LIMIT {limit}", None)

    def tong_hop(self, tu, den, doi_tuong, khoa, loai_phieu,
                 chi_doanh_thu) -> dict | None:
        """Dải tổng hợp của drawer — cộng trên CÙNG bộ lọc với bảng.

        `so_phieu` đếm DISTINCT: đó là con số người dùng mong đợi khi nhìn chữ
        "phiếu thu", còn `tong_dong` mới là số dòng của bảng.
        """
        rows = self._q(
            f"SELECT CAST(count(*) AS integer) AS tong_dong, "
            f"       CAST(count(DISTINCT f.so_phieu) AS integer) AS so_phieu, "
            f"       CAST(count(DISTINCT f.ma_benh_nhan) AS integer) AS so_benh_nhan, "
            f"       coalesce(sum(f.thanh_tien), 0) AS tong_tien, "
            f"       coalesce(sum(f.bhyt_tra), 0) AS tong_bhyt, "
            f"       coalesce(sum({self.cot_bh_tu()}), 0) AS tong_bh_tu, "
            f"       coalesce(sum(f.bn_tra), 0) AS tong_bn "
            f"{self._tu_dau(self._dieu_kien(tu, den, doi_tuong, khoa, loai_phieu, chi_doanh_thu))}",
            None)
        return rows[0] if rows else None

    def khoang_ngay(self) -> dict | None:
        """Ngày đầu và ngày cuối CÓ DỮ LIỆU trong `fact_thu_ngan`.

        Để giao diện chặn hai đầu ô chọn ngày. Không có nó thì lịch cho chọn 2019
        hay 2030, bấm vào là bảng trắng và người dùng không phân biệt được "chưa có
        dữ liệu" với "màn hình hỏng".

        KHÔNG lọc `la_doanh_thu`: đây là khoảng dữ liệu CỦA BẢNG, không phải khoảng
        có doanh thu. Siết theo doanh thu thì một ngày chỉ có phiếu tạm ứng sẽ nằm
        ngoài lịch, trong khi nó vẫn là một ngày kho có ghi nhận.

        ⚠️ KHÔNG chặn những ngày RỖNG NẰM GIỮA hai đầu: chủ nhật, nghỉ lễ, hay ngày
        ingest lỡ nhịp đều là thông tin thật. Chặn nốt chúng là giấu mất sự thật đó
        sau một ô lịch xám.
        """
        rows = self._q(
            f"SELECT min(date_key) AS tu, max(date_key) AS den "
            f"FROM {self.t('fact_thu_ngan')}", None)
        return rows[0] if rows else None

    def tuy_chon_loc(self, tu, den, chi_doanh_thu) -> list[dict] | None:
        """Danh mục cho hai ô lọc của drawer: KHOA và ĐỐI TƯỢNG THANH TOÁN.

        RÚT TỪ CHÍNH KỲ ĐANG XEM, không đọc `dim_phong_ban` / `dim_doi_tuong_thanh_toan`
        đầy đủ: dropdown liệt kê 7 khoa mà 5 khoa chọn vào ra bảng rỗng thì người
        dùng tưởng bộ lọc hỏng. Cùng quy ước với `khoa_co_canh_bao()` của
        `/billing-alerts` và `statusOptions` của drawer TAT bên M03.

        ⚠️ KHÔNG áp bộ lọc khoa/đối tượng đang bật (truyền None cho cả hai). Áp vào
        thì chọn một khoa xong dropdown chỉ còn đúng khoa đó, và người dùng không
        còn đường quay lại ngoài việc đóng drawer mở lại.

        MỘT CÂU cho cả hai danh mục (UNION ALL) thay vì hai lượt gọi Trino: cùng
        một bảng, cùng một khoảng ngày, và drawer cần cả hai cùng lúc — tách ra là
        thêm một vòng mạng mà không đổi được gì.

        `loai_phieu` KHÔNG có danh mục ở đây, và đó là chủ ý: drawer luôn chạy với
        `chi_doanh_thu=True`, mà chỉ 'Thu tiền' mới ghi nhận doanh thu (xem
        `LOAI_PHIEU` ở common/repository.py). Danh mục 4 loại thì 3 loại bấm vào ra
        bảng rỗng — đúng cái bẫy mà hàm này sinh ra để tránh.
        """
        goc = self._dieu_kien(tu, den, None, None, None, chi_doanh_thu)
        # Loại dòng chưa gán khoa / chưa gán đối tượng ra khỏi DANH MỤC (chúng vẫn
        # nằm trong bảng): một lựa chọn rỗng trong dropdown không lọc được gì mà
        # lại chiếm chỗ, và nhãn của nó thì không có gì để hiện.
        return self._q(
            f"SELECT 'khoa' AS loai, f.ma_phong_ban AS ma, "
            f"       coalesce(p.ten_phong_ban, f.ma_phong_ban) AS ten, "
            f"       CAST(count(*) AS integer) AS so_dong "
            f"{self._tu_dau(goc + 'AND f.ma_phong_ban IS NOT NULL ')}"
            f"GROUP BY f.ma_phong_ban, p.ten_phong_ban "
            f"UNION ALL "
            f"SELECT 'doi_tuong', CAST(f.doi_tuong_key AS varchar), "
            f"       coalesce(t.ten_doi_tuong, CAST(f.doi_tuong_key AS varchar)), "
            f"       CAST(count(*) AS integer) "
            f"{self._tu_dau(goc + 'AND f.doi_tuong_key IS NOT NULL ')}"
            f"GROUP BY f.doi_tuong_key, t.ten_doi_tuong "
            f"ORDER BY 1, 3", None)
