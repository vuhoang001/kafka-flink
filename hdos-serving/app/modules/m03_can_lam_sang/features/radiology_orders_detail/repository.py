"""Truy vấn /radiology/orders-detail — drill-down của 3 card CĐHA.

MỘT SLICE, BA TRUY VẤN, mỗi truy vấn PHẢI khớp ĐÚNG điều kiện của card sinh ra nó
(`radiology_kpis/repository.py`). Đây là yêu cầu cứng, không phải chi tiết phong
cách: người dùng bấm vào card "18" rồi thấy bảng 17 dòng thì không còn tin con số
nào trên màn hình nữa, và sai lệch kiểu đó không có lỗi nào báo ra.

Bảng đối chiếu card ↔ truy vấn ở đây:

  Card "Chỉ định CĐHA"  ← `chi_dinh_theo_modality()`
      date(t_chi_dinh) = <ngày báo cáo>, MỌI modality, LEFT JOIN dim_nhom (nhóm lạ
      gom vào 'Khác' chứ không bị loại)                     → `chi_dinh_trong_ngay()`

  Card "TAT CT thường"  ← `tat_ct()`
      JOIN (không LEFT) dim_nhom, ten_nhom_dv_cdha = 'CT',
      da_xay_ra(t_tra_kq) AND da_xay_ra(t_chi_dinh),
      date(t_tra_kq) = <ngày báo cáo>                       → `tat_ct_tung_ca()`

  Card "Hàng chờ CT"    ← `hang_cho_ct()`
      JOIN dim_nhom, 'CT', da_xay_ra(t_chi_dinh) AND chua_xay_ra(t_thuc_hien),
      KHÔNG lọc ngày (hàng chờ tại thời điểm hiện tại)      → `hang_cho_ct_chi_tiet()`

BA CHỖ DỄ SAI, cả ba đều làm drawer ÍT dòng hơn card mà không báo lỗi:

1. `f.ma_modality`, KHÔNG phải `ma_nhom_dv_cdha` như SQL trong spec viết. Viết theo
   spec thì Trino báo "column not found", `query_or` nuốt lỗi, drawer im lặng rỗng.

2. `dim_benh_nhan` phải LEFT JOIN. `/radiology/orders` dùng JOIN thường, nhưng câu
   đó không phải drill-down của card nào nên lệch cũng không ai thấy. Ở đây card chỉ
   `count(*)` trên `fact_cdha`, không đụng bảng bệnh nhân — INNER JOIN sẽ nuốt mất ca
   có mã bệnh nhân ngoài danh mục, và đó đúng là ca cần nhìn nhất.

3. `dim_trang_thai_cls` LEFT JOIN kèm `loai = 'CĐHA'`. Thiếu `loai` thì một mã trùng
   giữa XN và CĐHA nhân đôi dòng; dùng INNER JOIN thì ca có mã trạng thái lạ biến mất.

NGÀY truyền vào đã được service kiểm định đúng dạng YYYY-MM-DD trước khi xuống đây
nên nối vào SQL là an toàn. Các bộ lọc còn lại (nhóm, trạng thái) là chuỗi người dùng
chọn nên lọc trong Python — cùng quy ước với `/lab/pending-samples`.
"""

from ...common.repository import LOAI_CDHA, MODALITY_CT, BaseClsRepository


class RadiologyOrdersDetailRepository(BaseClsRepository):
    # ── Mảnh SQL dùng chung cho cả 3 truy vấn ────────────────────────────────
    #
    # Một bộ cột duy nhất cho cả 3 loại drill-down: mỗi loại chỉ HIỆN một tập con
    # (spec liệt kê cột khác nhau cho từng card), nhưng trả đủ ở đây thì service và
    # FE không phải phân nhánh theo hình dạng dữ liệu, chỉ phân nhánh theo cột hiển
    # thị. Payload chênh vài trường trên tối đa 200 dòng/trang.

    def _cot(self) -> str:
        """Danh sách cột SELECT — giống hệt nhau ở cả 3 truy vấn."""
        return (
            f"CAST(f.id_cdha AS varchar)                 AS id, "
            f"f.accession_number                         AS accession_number, "
            f"f.ma_benh_nhan                             AS ma_benh_nhan, "
            f"coalesce(bn.ten_benh_nhan, f.ma_benh_nhan) AS ten_benh_nhan, "
            # coalesce 'Khác' KHỚP ĐÚNG card "Chỉ định CĐHA": card cũng gom modality
            # lạ vào 'Khác' thay vì bỏ đi, nên tổng hai bên bằng nhau.
            f"coalesce(m.ten_nhom_dv_cdha, 'Khác')       AS ten_nhom_dv_cdha, "
            f"f.ma_dv_cdha                               AS ma_dv_cdha, "
            f"dv.ten_dv_cdha                             AS ten_dv_cdha, "
            f"ts.ten_trang_thai                          AS ten_trang_thai, "
            f"CAST({self.ts('f.t_chi_dinh')} AS varchar)  AS t_chi_dinh, "
            f"CAST({self.ts('f.t_thuc_hien')} AS varchar) AS t_thuc_hien, "
            f"CAST({self.ts('f.t_tra_kq')} AS varchar)    AS t_tra_kq, "
            # TAT của CHÍNH ca này, tính thẳng từ 2 mốc theo công thức card
            # (`date_diff('minute', t_chi_dinh, t_tra_kq)`). NULL khi chưa trả kết
            # quả — đúng nghĩa "ca này chưa có TAT", đừng thay bằng 0.
            #
            # CỐ Ý KHÔNG dùng cột `f.tat_phut` bên gửi tính sẵn: card không dùng nó,
            # nên dùng ở đây là mở đường cho drawer lệch card khi bên gửi bỏ trống.
            # Vẫn trả kèm `tat_phut_nguon` để đối chiếu định kỳ hai bên.
            f"CAST(date_diff('minute', {self.ts('f.t_chi_dinh')}, "
            f"               {self.ts('f.t_tra_kq')}) AS integer) AS tat_phut, "
            f"CAST(f.tat_phut AS integer)                AS tat_phut_nguon, "
            # Ngưỡng chuẩn theo TỪNG DỊCH VỤ (dim_dich_vu_cdha), không phải theo
            # nhóm như bên XN: CT sọ não và CT bụng có chuẩn khác nhau.
            f"CAST(dv.tat_tieu_chuan_phut AS integer)    AS tat_tieu_chuan_phut"
        )

    def _bang(self, modality_inner: bool) -> str:
        """FROM + các JOIN.

        `modality_inner=True` → INNER JOIN dim_nhom_dv_cdha, dùng cho 2 card CT vì
        card của chúng cũng INNER JOIN (ca có modality lạ KHÔNG được đếm). Card "Chỉ
        định CĐHA" thì LEFT JOIN, nên nó truyền False — xem bẫy #1 ở đầu file.
        """
        noi_modality = "JOIN" if modality_inner else "LEFT JOIN"
        return (
            f"FROM {self.t('fact_cdha')} f "
            # LEFT JOIN — xem bẫy #2 đầu file.
            f"LEFT JOIN {self.t('dim_benh_nhan')} bn ON bn.ma_benh_nhan = f.ma_benh_nhan "
            # ⚠️ f.ma_modality, không phải ma_nhom_dv_cdha.
            f"{noi_modality} {self.t('dim_nhom_dv_cdha')} m "
            f"       ON m.ma_nhom_dv_cdha = f.ma_modality "
            f"LEFT JOIN {self.t('dim_dich_vu_cdha')} dv ON dv.ma_dv_cdha = f.ma_dv_cdha "
            # ⚠️ loai = 'CĐHA' bắt buộc — xem bẫy #3.
            f"LEFT JOIN {self.t('dim_trang_thai_cls')} ts "
            f"       ON ts.ma_trang_thai = f.ma_trang_thai AND ts.loai = '{LOAI_CDHA}' "
        )

    def _moc_ngay(self, ngay: str | None) -> str:
        """Biểu thức ngày lọc: ngày người dùng chọn, hoặc SQL con ngày báo cáo."""
        return f"date '{ngay}'" if ngay else self._ngay_neo("fact_cdha")

    # ── Ba truy vấn, mỗi truy vấn cho một card ───────────────────────────────

    def chi_dinh_trong_ngay(self, ngay: str | None) -> list[dict] | None:
        """Mọi ca CĐHA CHỈ ĐỊNH trong một ngày — drill-down card "Chỉ định CĐHA".

        Không lọc modality và không lọc trạng thái: card đếm TOÀN BỘ ca chỉ định
        trong ngày, kể cả ca đã trả kết quả. Người dùng lọc thêm thì lọc ở service.

        `ngay_moc` = ngày CHỈ ĐỊNH, vì đó là cột card lọc theo.
        """
        return self._q(
            f"SELECT {self._cot()}, "
            f"       CAST(date({self.ts('f.t_chi_dinh')}) AS varchar) AS ngay_moc "
            f"{self._bang(modality_inner=False)}"
            f"WHERE date({self.ts('f.t_chi_dinh')}) = {self._moc_ngay(ngay)} "
            f"ORDER BY {self.ts('f.t_chi_dinh')} DESC", None)

    def tat_ct_tung_ca(self, ngay: str | None) -> list[dict] | None:
        """Từng ca CT đã TRẢ KẾT QUẢ trong một ngày — drill-down card "TAT CT thường".

        CA CHẬM NHẤT LÊN ĐẦU. Đó là lý do tồn tại của bảng này: trung bình 65 phút
        không phân biệt được "cả ngày đều 65 phút" với "8 ca 30 phút + 1 ca 5 tiếng",
        mà hai tình huống đó đòi hai cách xử lý khác hẳn nhau.

        Lọc theo `date(t_tra_kq)` (cột card lọc theo) chứ không theo ngày chỉ định,
        nên `ngay_moc` ở đây là NGÀY TRẢ KẾT QUẢ — service dùng nó để biết đang xem
        ngày nào. Ngày mặc định vẫn neo theo `t_chi_dinh` (`_ngay_neo`), đúng như card.
        """
        return self._q(
            f"SELECT {self._cot()}, "
            f"       CAST(date({self.ts('f.t_tra_kq')}) AS varchar) AS ngay_moc "
            f"{self._bang(modality_inner=True)}"
            f"WHERE m.ten_nhom_dv_cdha = '{MODALITY_CT}' "
            # Phải khớp card `radiology_kpis` — xem `da_xay_ra`.
            f"  AND {self.da_xay_ra('f.t_tra_kq')} AND {self.da_xay_ra('f.t_chi_dinh')} "
            f"  AND date({self.ts('f.t_tra_kq')}) = {self._moc_ngay(ngay)} "
            f"ORDER BY date_diff('minute', {self.ts('f.t_chi_dinh')}, "
            f"                   {self.ts('f.t_tra_kq')}) DESC", None)

    def hang_cho_ct_chi_tiet(self) -> list[dict] | None:
        """Ca CT đã chỉ định mà CHƯA chụp — drill-down card "Hàng chờ CT".

        KHÔNG LỌC NGÀY trong SQL, và đây là điểm khác hai truy vấn trên. Card đếm
        hàng tồn tại thời điểm hiện tại (mọi ngày, đúng spec "Realtime"), còn spec
        drawer lại cho lọc theo từng ngày. Kéo cả tập về rồi lọc trong Python cho
        phép trả CẢ HAI con số từ một truy vấn — tổng tồn (khớp card) và số của ngày
        đang xem — mà không phải chạy hai câu có nguy cơ lệch nhau. Cùng cách đã dùng
        ở `/lab/pending-samples`.

        Tập này là HÀNG CHỜ nên nhỏ theo bản chất: ca đã chụp rơi khỏi tập ngay, nên
        nó không lớn dần theo lịch sử.

        CA CHỜ LÂU NHẤT LÊN ĐẦU (t_chi_dinh tăng dần) — ngược với hai bảng kia. Ở đây
        thứ cần điều phối là ca đã nằm chờ lâu nhất, không phải ca vừa mới chỉ định.
        """
        return self._q(
            f"SELECT {self._cot()}, "
            f"       CAST(date({self.ts('f.t_chi_dinh')}) AS varchar) AS ngay_moc "
            f"{self._bang(modality_inner=True)}"
            f"WHERE m.ten_nhom_dv_cdha = '{MODALITY_CT}' "
            # Phải khớp card "Hàng chờ CT" — xem `da_xay_ra`/`chua_xay_ra`.
            f"  AND {self.da_xay_ra('f.t_chi_dinh')} "
            f"  AND {self.chua_xay_ra('f.t_thuc_hien')} "
            f"ORDER BY {self.ts('f.t_chi_dinh')} ASC", None)
