"""Business logic /lab/tat — TAT thực tế vs tiêu chuẩn theo từng nhóm XN.

Cờ `ok` tính TẠI ĐÂY chứ không để FE so: ngưỡng nằm ở `dim_nhom_xn`, và cùng một
phép so sánh viết lại ở FE là chỗ để hai bên lệch nhau. Nhóm chưa khai
`tat_tieu_chuan_phut` thì `ok = None` — "không có ngưỡng để so" khác hẳn "đạt".
"""

from .repository import LabTatRepository


class LabTatService:
    def __init__(self, repo: LabTatRepository):
        self.repo = repo

    def tat(self) -> list[dict]:
        rows = self.repo.tat_theo_nhom_xn()
        if not rows:
            return []
        out = []
        for r in rows:
            thuc_te, chuan = r["tat_thuc_te_phut"], r["tat_tieu_chuan_phut"]
            out.append({
                "ten_nhom_xn": r["nhom"],
                "tat_thuc_te_phut": thuc_te,
                "tat_tieu_chuan_phut": chuan,
                "so_ca": r["so_ca"],
                "ok": None if (thuc_te is None or chuan is None) else thuc_te <= chuan,
            })
        return out
