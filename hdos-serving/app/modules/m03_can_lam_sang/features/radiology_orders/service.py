"""Business logic /radiology/orders.

Theo spec, bảng gồm 5 cột dữ liệu: Bệnh nhân · Nhóm dv CĐHA · Chỉ định · Trạng thái
· BS đọc. Cột "Action" (xem kết quả/phim) spec đánh dấu No — kết quả chi tiết và
file DICOM đọc trên HIS/PACS Viewer, dashboard này không dựng lại chỗ đó.

Giữ thêm `accession_number` và `t_chi_dinh` dù spec không liệt kê: accession là số
để tra cứu ca trên PACS (người dùng cần đọc được nó), còn mốc chỉ định để sắp xếp
và biết ca nào đã chờ lâu.
"""

from .repository import ImagingOrdersRepository

PLACEHOLDER = "—"


class ImagingOrdersService:
    def __init__(self, repo: ImagingOrdersRepository):
        self.repo = repo

    def orders(self, limit: int) -> list[dict]:
        rows = self.repo.dang_xu_ly(limit)
        if not rows:
            return []
        return [
            {
                "id": r.get("id_cdha") or r.get("accession_number") or f"CDHA-{i + 1}",
                "accession_number": r.get("accession_number"),
                "ma_benh_nhan": r["ma_benh_nhan"],
                "ten_benh_nhan": r["ten_benh_nhan"],
                "ten_nhom_dv_cdha": r.get("ten_nhom_dv_cdha") or PLACEHOLDER,
                "ten_dv_cdha": r.get("ten_dv_cdha") or PLACEHOLDER,
                # Trạng thái NULL = mã không có trong danh mục. Nói thẳng ra thay vì
                # đoán "Đã chỉ định" — dòng này là dấu hiệu danh mục đang thiếu.
                "ten_trang_thai": r.get("ten_trang_thai") or "Không rõ trạng thái",
                "bs_doc": r.get("bs_doc") or PLACEHOLDER,
                "t_chi_dinh": r.get("t_chi_dinh"),
            }
            for i, r in enumerate(rows)
        ]
