"""Truy vấn /radiology/orders — chỉ định CĐHA ĐANG XỬ LÝ."""

from ...common.repository import LOAI_CDHA, TRANG_THAI_TRA_KQ, BaseClsRepository


class ImagingOrdersRepository(BaseClsRepository):
    def dang_xu_ly(self, limit: int) -> list[dict] | None:
        """Ca CĐHA chỉ định trong ngày báo cáo mà CHƯA trả kết quả.

        Ba điểm dễ sai:

        1. `ts.loai = 'CĐHA'` là BẮT BUỘC — `dim_trang_thai_cls` dùng chung cho XN
           lẫn CĐHA, khoá chỉ một cột. Nếu partner lỡ đặt trùng mã giữa hai loại thì
           join thiếu `loai` sẽ NHÂN ĐÔI dòng của mỗi ca.

        2. `ts.ten_trang_thai IS NULL OR <> 'Trả kết quả'` — không được viết gọn
           thành `<> 'Trả kết quả'`: trong SQL, NULL <> 'x' ra NULL (không phải
           TRUE), nên ca có mã trạng thái lạ/thiếu danh mục sẽ BIẾN MẤT lặng lẽ khỏi
           bảng "đang xử lý" — đúng những ca bất thường nhất cần nhìn.

        3. `f.ma_modality`, không phải `ma_nhom_dv_cdha` như spec viết.
        """
        return self._q(
            f"SELECT CAST(f.id_cdha AS varchar) AS id_cdha, "
            f"       f.accession_number, "
            f"       bn.ma_benh_nhan, bn.ten_benh_nhan, "
            f"       m.ten_nhom_dv_cdha, dv.ten_dv_cdha, "
            f"       ts.ten_trang_thai, "
            f"       nv.ten_nhan_vien AS bs_doc, "
            f"       CAST({self.ts('f.t_chi_dinh')} AS varchar) AS t_chi_dinh "
            f"FROM {self.t('fact_cdha')} f "
            f"JOIN {self.t('dim_benh_nhan')} bn ON bn.ma_benh_nhan = f.ma_benh_nhan "
            f"LEFT JOIN {self.t('dim_nhom_dv_cdha')} m "
            f"       ON m.ma_nhom_dv_cdha = f.ma_modality "
            f"LEFT JOIN {self.t('dim_dich_vu_cdha')} dv ON dv.ma_dv_cdha = f.ma_dv_cdha "
            f"LEFT JOIN {self.t('dim_trang_thai_cls')} ts "
            f"       ON ts.ma_trang_thai = f.ma_trang_thai AND ts.loai = '{LOAI_CDHA}' "
            f"LEFT JOIN {self.t('dim_nhan_vien')} nv ON nv.ma_nhan_vien = f.ma_bs_doc "
            f"WHERE (ts.ten_trang_thai IS NULL "
            f"       OR ts.ten_trang_thai <> '{TRANG_THAI_TRA_KQ}') "
            f"  AND date({self.ts('f.t_chi_dinh')}) = "
            f"      {self._ngay_moi_nhat('fact_cdha', 't_chi_dinh')} "
            f"ORDER BY {self.ts('f.t_chi_dinh')} DESC "
            f"LIMIT {limit}", None)
