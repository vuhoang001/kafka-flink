"""Truy vấn /credentials/expiring — tab "Credentialing & CME"."""

from ...common.repository import NGUONG_CANH_BAO_NGAY, BaseNhanSuRepository


class CredentialsExpiringRepository(BaseNhanSuRepository):
    """Danh sách CHỨNG CHỈ (một dòng một tờ), khác hẳn thẻ KPI đếm NGƯỜI.

    Hai khác biệt so với `cchn_sap_het_han()` của thẻ card 4, cả hai đều theo spec
    và đều CÓ CHỦ Ý (bẫy #6 ở `common/repository.py`):

        thẻ card 4  → CHỈ loại 'CCHN', count(DISTINCT ma_nhan_vien)
        tab này     → MỌI loại chứng chỉ, mỗi tờ một dòng

    Nên số dòng ở đây LỚN HƠN số trên thẻ. Đừng "sửa cho khớp".

    CỬA SỔ MẶC ĐỊNH GỒM CẢ SỐ ÂM (`< nguong`, không phải `BETWEEN 0 AND nguong`):
    chứng chỉ ĐÃ quá hạn phải nằm trong danh sách cần xử lý — nó khẩn cấp hơn tờ
    còn 89 ngày, mà lọc `>= 0` thì đúng nhóm khẩn cấp nhất biến mất khỏi màn hình
    quản lý chứng chỉ.

    KHÔNG lọc `co_con_hieu_luc` ở đây (khác thẻ card 4): tờ đã thu hồi vẫn phải
    hiện trong tab QUẢN LÝ hồ sơ — người phụ trách cần thấy nó để xử lý. Chỉ thẻ
    "cần gia hạn" mới loại nó ra, vì thu hồi thì gia hạn không giải quyết gì.
    """

    def expiring(self, nhan_vien=None, trong_ngay=NGUONG_CANH_BAO_NGAY,
                 tat_ca=False) -> list[dict] | None:
        con_lai = self._con_lai_sql()
        dieu_kien = ""
        if not tat_ca:
            dieu_kien += f" AND {con_lai} < {int(trong_ngay)}"
        if nhan_vien:
            # Khớp theo MÃ (chính xác) HOẶC TÊN (một phần, không phân biệt hoa
            # thường) — spec ghi bộ lọc là "Select box có kèm search", nên nó nhận
            # cả thứ người dùng chọn (mã) lẫn thứ người dùng gõ (tên).
            dieu_kien += (f" AND (c.ma_nhan_vien = '{nhan_vien}' "
                          f"      OR lower(n.ten_nhan_vien) LIKE lower('%{nhan_vien}%'))")

        return self._q(
            f"SELECT c.id_chung_chi, c.ma_nhan_vien, n.ten_nhan_vien, n.vai_tro, "
            f"       n.ma_khoa AS ma_phong_ban, p.ten_phong_ban, "
            f"       c.ma_loai_chung_chi, l.ten_loai AS ten_loai_chung_chi, "
            f"       c.ma_so_chung_chi, c.ngay_cap, c.ngay_het_han, "
            f"       CAST({con_lai} AS integer) AS so_ngay_con_lai, "
            f"       coalesce(c.co_con_hieu_luc, true) AS co_con_hieu_luc "
            f"FROM {self.t('dim_chung_chi_hanh_nghe')} c "
            f"JOIN {self.t('dim_nhan_vien')} n ON n.ma_nhan_vien = c.ma_nhan_vien "
            f"LEFT JOIN {self.t('dim_phong_ban')} p ON p.ma_phong_ban = n.ma_khoa "
            f"LEFT JOIN {self.t('dim_loai_chung_chi')} l "
            f"       ON l.ma_loai = c.ma_loai_chung_chi "
            # Chứng chỉ VÔ THỜI HẠN (ngay_het_han NULL) không có gì để cảnh báo —
            # loại thẳng ở SQL. Để lọt vào thì `date_diff` ra NULL và dòng đó rơi
            # vào nhánh nào là tuỳ cách viết điều kiện, tức là một quả bom hẹn giờ
            # (bẫy #3 ở `common/repository.py`).
            f"WHERE c.ngay_het_han IS NOT NULL{dieu_kien} "
            # Quá hạn LÂU NHẤT lên đầu (số âm nhỏ nhất trước), rồi tới sắp hết hạn.
            # Đây là thứ tự ưu tiên xử lý, và nó dùng được chính vì `so_ngay_con_lai`
            # giữ nguyên dấu âm thay vì bị kẹp về 0.
            f"ORDER BY so_ngay_con_lai ASC, n.ten_nhan_vien", None)
