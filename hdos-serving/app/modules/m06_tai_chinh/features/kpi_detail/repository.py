"""Truy vấn /kpis/detail — drill-down của 4 card KPI.

CHỈ CÓ SQL CỦA MỘT CARD Ở ĐÂY. Ba card kia (Doanh thu hôm nay · Doanh thu tháng ·
Sai lệch RPA) đã có nghiệp vụ riêng với câu truy vấn riêng, nên service uỷ quyền
thẳng cho `RevenueDetailService` / `BillingAlertsService` thay vì chép SQL sang.

Vì sao uỷ quyền chứ không chép: drill-down chép điều kiện của card rồi để hai bên
tự sống là bẫy kinh điển — card báo 6, bảng ra 8 dòng, không ai biết tin số nào
(xem `LOC` bên `m07/features/kpi_detail/repository.py`, nơi phải gom điều kiện
thành hằng đúng vì lý do đó). Ở đây tập dữ liệu sau card ĐÃ là một endpoint hoàn
chỉnh, nên cách chắc chắn nhất là gọi lại chính nó.

Card "Đối soát BHYT" là card DUY NHẤT chưa có danh sách đứng sau, và nó KHÔNG
dùng lại được `/insurance-claims`: bảng đó lọc hồ sơ CHƯA hoàn tất
(`trang_thai_hien_tai <> 'CHAP_NHAN'`), còn card này tính trên hồ sơ ĐÃ CÓ KẾT QUẢ
— hai tập gần như bù nhau, chỉ giao ở phần TỪ CHỐI.
"""

from ...common.repository import TT_CHAP_NHAN, TT_TU_CHOI, BaseTaiChinhRepository

# Bốn card, khoá phải khớp `CARD_*` bên service và khớp cột `card` mà `/kpis` trả.
CARD_DT_NGAY, CARD_DT_THANG = "doanh_thu_ngay", "doanh_thu_thang"
CARD_RPA, CARD_DOI_SOAT = "sai_lech_rpa", "doi_soat_bhyt"

# Bộ lọc phụ của card "Đối soát BHYT": xem hồ sơ được chấp nhận hay bị từ chối.
KQ_CHAP_NHAN, KQ_TU_CHOI = "chap_nhan", "tu_choi"
_KQ_SQL = {KQ_CHAP_NHAN: TT_CHAP_NHAN, KQ_TU_CHOI: TT_TU_CHOI}


class KpiDetailRepository(BaseTaiChinhRepository):
    """Hồ sơ BHYT ĐÃ CÓ KẾT QUẢ — tập đứng sau card "Đối soát BHYT"."""

    def thang_ket_qua_moi(self) -> str | None:
        """Tháng có kết quả BHXH mới nhất ('2026-07') — mốc neo của card.

        Neo theo `time_BHXH_tra_ket_qua`, KHÔNG theo ngày báo cáo của doanh thu:
        BHXH trả lời theo tuần, còn thu ngân chạy realtime. Dùng chung mốc thì
        tháng nào BHXH chưa trả kết quả sẽ làm cả card lẫn drawer rỗng.
        """
        rows = self._q(
            f"SELECT format_datetime(max({self.ts('f.time_bhxh_tra_ket_qua')}), 'yyyy-MM') "
            f"       AS m "
            f"FROM {self.t('fact_ra_soat_ho_so_bhyt')} f", None)
        return rows[0]["m"] if rows and rows[0]["m"] else None

    # Bốn cột ô tìm kiếm quét — CÙNG BỘ với `/billing-alerts` (`COT_TIM` bên đó).
    # Hai bảng hiện cùng một loại bản ghi, nên gõ "Ung bướu" ở drawer này và ở bảng
    # cảnh báo phải quét cùng những cột; lệch bộ cột là hai chỗ trả hai tập khác
    # nhau cho cùng một từ khoá.
    COT_TIM = ("f.ma_ho_so", "b.ten_benh_nhan", "p.ten_phong_ban", "f.loi_rpa")

    def thang_co_ket_qua(self, limit: int = 24) -> list[dict] | None:
        """Các THÁNG có hồ sơ đã nhận kết quả từ BHXH — options của ô lọc thời gian.

        DANH SÁCH RỜI RẠC, KHÔNG PHẢI Ô CHỌN THÁNG tự do: BHXH trả lời theo đợt,
        nên có tháng không nhận được hồ sơ nào. Cho chọn tháng bất kỳ thì người dùng
        bấm trúng tháng trống rồi tưởng bộ lọc hỏng; "07/2026 (14 hồ sơ)" trả lời
        sẵn cả câu "tháng nào có gì để xem".

        Cùng điều kiện `time_bhxh_tra_ket_qua IS NOT NULL` với `thang_ket_qua_moi()`,
        nên phần tử ĐẦU của danh sách chính là tháng mặc định của card.
        """
        moc = self.ts("f.time_bhxh_tra_ket_qua")
        return self._q(
            f"SELECT format_datetime({moc}, 'yyyy-MM') AS thang, "
            f"       CAST(count(*) AS integer) AS so_ho_so "
            f"FROM {self.t('fact_ra_soat_ho_so_bhyt')} f "
            f"WHERE f.time_bhxh_tra_ket_qua IS NOT NULL "
            f"GROUP BY format_datetime({moc}, 'yyyy-MM') "
            f"ORDER BY 1 DESC LIMIT {int(limit)}", None)

    def _dieu_kien(self, thang: str | None, ket_qua: str | None,
                   khoa: str | None, q: str | None = None) -> str:
        """Fragment WHERE dùng CHUNG cho câu lấy dòng và câu đếm.

        `time_BHXH_tra_ket_qua IS NOT NULL` là ĐIỀU KIỆN CỦA CARD, luôn có mặt —
        bỏ nó đi thì drawer kéo cả hồ sơ đang chờ vào, và mẫu số của tỷ lệ trên
        card không còn là mẫu số của bảng bên dưới.
        """
        moc = self.ts("f.time_bhxh_tra_ket_qua")
        dk = [f"{moc} IS NOT NULL"]
        if thang:
            dk.append(f"format_datetime({moc}, 'yyyy-MM') = '{thang}'")
        if ket_qua in _KQ_SQL:
            dk.append(f"f.trang_thai_hien_tai = '{_KQ_SQL[ket_qua]}'")
        if khoa:
            dk.append(f"f.ma_phong_ban = '{khoa}'")
        if q:
            # `coalesce` trước khi `LIKE`: cột NULL cho ra NULL chứ không phải
            # false, và dòng rụng khỏi kết quả — cùng cái bẫy đã ghi ở
            # `billing_alerts/repository.py`. `q` đã qua `safe_str` ở service.
            ve = " OR ".join(
                f"lower(coalesce({c}, '')) LIKE '%{q.lower()}%'" for c in self.COT_TIM)
            dk.append(f"({ve})")
        return f"WHERE {' AND '.join(dk)} "

    def khoa_co_ket_qua(self, thang: str | None) -> list[dict] | None:
        """Khoa CÓ hồ sơ đã nhận kết quả trong tháng — options của ô lọc khoa.

        Rút từ chính tập của card, KHÔNG lấy `dim_phong_ban` đầy đủ: cùng lý do và
        cùng cách làm với `khoa_co_canh_bao()` của `/billing-alerts`.

        KHÔNG áp `ket_qua`/`khoa`/`q` đang bật — nếu áp, lọc "từ chối" xong thì
        dropdown chỉ còn những khoa có hồ sơ bị từ chối, và bỏ lọc khoa ra thì
        danh mục lại nhảy. Danh mục phải đứng yên trong suốt phiên lọc.
        """
        return self._q(
            f"SELECT f.ma_phong_ban, "
            f"       coalesce(p.ten_phong_ban, f.ma_phong_ban) AS ten_phong_ban, "
            f"       CAST(count(*) AS integer) AS so_ho_so "
            f"{self.ho_so_tu_dau(self._dieu_kien(thang, None, None))}"
            f"  AND f.ma_phong_ban IS NOT NULL "
            f"GROUP BY f.ma_phong_ban, p.ten_phong_ban "
            f"ORDER BY 2", None)

    def danh_sach(self, thang, ket_qua, khoa,
                  limit: int, offset: int, q=None) -> list[dict] | None:
        """Một TRANG. Sắp: TỪ CHỐI LÊN ĐẦU, rồi mới nhất trước.

        Người mở drawer từ card "93,3% chấp nhận" là đang đi tìm 6,7% còn lại —
        sắp thuần theo thời gian thì một hồ sơ bị từ chối nằm lẫn giữa vài chục hồ
        sơ đã duyệt và phải lật trang mới thấy.
        """
        return self._q(
            f"{self.ho_so_select()}"
            f"{self.ho_so_tu_dau(self._dieu_kien(thang, ket_qua, khoa, q))}"
            f"ORDER BY CASE WHEN f.trang_thai_hien_tai = '{TT_TU_CHOI}' THEN 0 ELSE 1 END, "
            f"         {self.ts('f.time_bhxh_tra_ket_qua')} DESC, f.ma_ho_so "
            f"OFFSET {offset} LIMIT {limit}", None)

    def tong_hop(self, thang, ket_qua, khoa, q=None) -> dict | None:
        """Đếm + tổng tiền, trên CÙNG bộ lọc với danh sách.

        Trả cả `chap_nhan` lẫn `tu_choi` để service tính lại được tỷ lệ trên chính
        tập đang xem — lọc một khoa mà tỷ lệ vẫn của toàn viện thì con số đó không
        nói gì về khoa đang mở.
        """
        rows = self._q(
            f"SELECT CAST(count(*) AS integer) AS tong, "
            f"       CAST(count_if(f.trang_thai_hien_tai = '{TT_CHAP_NHAN}') AS integer) "
            f"            AS chap_nhan, "
            f"       CAST(count_if(f.trang_thai_hien_tai = '{TT_TU_CHOI}') AS integer) "
            f"            AS tu_choi, "
            f"       coalesce(sum(f.bhxh_de_nghi_tt), 0) AS tong_de_nghi, "
            f"       round(avg(date_diff('day', {self.ts('f.time_gui_ho_so')}, "
            f"                           {self.ts('f.time_bhxh_tra_ket_qua')})), 1) "
            f"            AS ngay_cho_tb "
            f"{self.ho_so_tu_dau(self._dieu_kien(thang, ket_qua, khoa, q))}", None)
        return rows[0] if rows else None
