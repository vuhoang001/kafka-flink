"""Truy vấn /lab/pending-samples — chi tiết mẫu ĐANG XỬ LÝ.

Drill-down của card "Mẫu đang xử lý" (/lab/kpis). Cùng một định nghĩa "đang xử lý"
với card đó — `t_lay_mau IS NOT NULL AND t_tra_kq IS NULL` — và cùng một câu điều
kiện, để con số trong drawer không bao giờ lệch con số trên card.
"""

from ...common.repository import BaseClsRepository


class PendingSamplesRepository(BaseClsRepository):
    def dang_xu_ly_chi_tiet(self) -> list[dict] | None:
        """Mọi mẫu đang xử lý, KHÔNG lọc ngày — lọc/phân trang do service làm.

        Vì sao không lọc ngày ngay trong SQL: card KPI đếm hàng tồn tại thời điểm
        hiện tại (không lọc ngày), còn drawer theo spec lại xem theo từng ngày. Kéo
        cả tập về rồi lọc trong Python cho phép trả CẢ HAI con số từ một truy vấn —
        tổng tồn (khớp card) và số của ngày đang xem — mà không phải chạy hai câu có
        nguy cơ lệch nhau. Tập này là HÀNG CHỜ nên nhỏ theo bản chất: mẫu đã trả kết
        quả rơi khỏi tập ngay, nên nó không lớn dần theo lịch sử.

        Lọc theo input người dùng cũng nằm ở service luôn, không nối chuỗi vào SQL —
        giống `m02/inpatients`.

        BA CHỖ DỄ SAI (xem đầy đủ ở common/repository.py):
          1. `f.ma_xn` trỏ `x.ma_dv_xn` — lệch tên cho cùng một khoá.
          2. `dim_trang_thai_cls` dùng chung XN/CĐHA, phải kèm `loai = 'XN'`, nếu
             không một mã trùng giữa hai loại sẽ nhân đôi dòng.
          3. LEFT JOIN chứ không JOIN: mẫu có mã XN ngoài danh mục vẫn phải hiện ra
             (gom nhóm 'Khác') — giấu nó đi thì bảng ít hơn card mà không ai biết vì
             sao, và đó lại đúng là dòng đang có vấn đề về danh mục.

        `t_thuc_hien` NULL là chuyện bình thường ở đây: mẫu đã lấy nhưng chưa vào
        máy (bậc "Chưa thực hiện" của phễu). Sắp xếp theo `t_lay_mau` chứ không theo
        `t_thuc_hien` để những dòng đó không bị dồn hết xuống cuối.
        """
        return self._q(
            f"SELECT CAST(f.id_kq_xn AS varchar)              AS id, "
            f"       f.ma_benh_nhan                           AS ma_benh_nhan, "
            f"       coalesce(bn.ten_benh_nhan, f.ma_benh_nhan) AS ten_benh_nhan, "
            f"       f.ma_xn                                  AS ma_xn, "
            f"       x.ten_xn                                 AS ten_xn, "
            f"       n.ten_nhom_xn                            AS ten_nhom_xn, "
            f"       ts.ten_trang_thai                        AS ten_trang_thai, "
            f"       CAST(date({self.ts('f.t_chi_dinh')}) AS varchar) AS ngay_chi_dinh, "
            f"       CAST({self.ts('f.t_chi_dinh')} AS varchar)  AS t_chi_dinh, "
            f"       CAST({self.ts('f.t_lay_mau')} AS varchar)   AS t_lay_mau, "
            f"       CAST({self.ts('f.t_thuc_hien')} AS varchar) AS t_thuc_hien "
            f"FROM {self.t('fact_ket_qua_xn')} f "
            f"LEFT JOIN {self.t('dim_benh_nhan')} bn ON bn.ma_benh_nhan = f.ma_benh_nhan "
            # ⚠️ f.ma_xn ↔ x.ma_dv_xn — lệch tên, xem bẫy #1.
            f"LEFT JOIN {self.t('dim_xet_nghiem')} x ON x.ma_dv_xn = f.ma_xn "
            f"LEFT JOIN {self.t('dim_nhom_xn')} n ON n.ma_nhom_xn = x.ma_nhom_xn "
            f"LEFT JOIN {self.t('dim_trang_thai_cls')} ts "
            f"       ON ts.ma_trang_thai = f.ma_trang_thai_cls AND ts.loai = 'XN' "
            # Phải khớp TỪNG CHỮ với card `/lab/kpis` — xem `da_xay_ra`/`chua_xay_ra`.
            f"WHERE {self.da_xay_ra('f.t_lay_mau')} AND {self.chua_xay_ra('f.t_tra_kq')} "
            f"ORDER BY {self.ts('f.t_lay_mau')} DESC", None)
