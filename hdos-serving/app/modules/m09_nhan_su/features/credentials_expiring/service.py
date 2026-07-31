"""Business logic /credentials/expiring — tab "Credentialing & CME".

HỢP ĐỒNG WIRE GIỮ NGUYÊN: `expiringCredentialResponseSchema` bên `hdos-v3` khai
4 khoá `staff · credential · expiry · days_left`, tất cả bắt buộc. Trường bổ sung
gửi kèm được (Zod bỏ qua khoá lạ), đổi tên 4 khoá đó thì vỡ.

`expiry` GIỮ ĐỊNH DẠNG dd/mm/yyyy của bản cũ: FE truyền thẳng ra giao diện
(`expiryLabel: credential.expiry`, không parse lại), nên đổi sang ISO là đổi thứ
người dùng nhìn thấy mà không ai nhận ra ở tầng code.
"""

from app.shared import gold

from ...common.repository import NGUONG_CANH_BAO_NGAY
from ...common.status import trang_thai_chung_chi


def _ddmmyyyy(iso) -> str:
    """'2026-07-15' → '15/07/2026'. Định dạng hiển thị của bản cũ."""
    s = str(iso)
    return f"{s[8:10]}/{s[5:7]}/{s[:4]}" if len(s) >= 10 else s


class CredentialsExpiringService:
    def __init__(self, repo):
        self.repo = repo

    def expiring(self, nhan_vien=None, trong_ngay=NGUONG_CANH_BAO_NGAY,
                 tat_ca=False) -> list[dict]:
        rows = self.repo.expiring(
            gold.safe_str(nhan_vien) if nhan_vien else None,
            trong_ngay, tat_ca)
        if rows is None:
            return []
        return [self._dong(r) for r in rows]

    def _dong(self, r: dict) -> dict:
        con_lai = r.get("so_ngay_con_lai")
        hieu_luc = r.get("co_con_hieu_luc") is not False
        nhan, tone = trang_thai_chung_chi(con_lai, hieu_luc)
        loai = r.get("ten_loai_chung_chi") or r.get("ma_loai_chung_chi") or "—"

        return {
            # ── 4 khoá của hợp đồng FE ──
            "staff": r.get("ten_nhan_vien") or r.get("ma_nhan_vien") or "—",
            "credential": loai,
            "expiry": _ddmmyyyy(r.get("ngay_het_han")),
            # ÂM = đã quá hạn. Giữ nguyên dấu: bảng sắp "quá hạn lâu nhất lên đầu"
            # bằng chính cột này, kẹp về 0 là mọi hồ sơ quá hạn trông giống nhau.
            "days_left": int(con_lai) if con_lai is not None else 0,

            # ── Trường bổ sung ──
            "id_chung_chi": r.get("id_chung_chi"),
            "ma_nhan_vien": r.get("ma_nhan_vien"),
            "vai_tro": r.get("vai_tro"),
            "ma_phong_ban": r.get("ma_phong_ban"),
            "ten_phong_ban": r.get("ten_phong_ban"),
            "ma_loai_chung_chi": r.get("ma_loai_chung_chi"),
            "ma_so_chung_chi": r.get("ma_so_chung_chi"),
            "ngay_cap": str(r["ngay_cap"]) if r.get("ngay_cap") else None,
            "ngay_het_han": str(r["ngay_het_han"]) if r.get("ngay_het_han") else None,
            "trang_thai": nhan,                  # Còn hạn | Sắp hết hạn | Quá hạn
            "tone": tone,                        # success | warning | critical
            "co_con_hieu_luc": hieu_luc,
        }
